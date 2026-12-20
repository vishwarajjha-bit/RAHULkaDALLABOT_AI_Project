"""Security helpers: Fernet session encryption, secret masking, and ACL checks."""

from __future__ import annotations

import base64
import hashlib
import logging
from typing import Iterable, List, Optional

logger = logging.getLogger(__name__)

try:
    from cryptography.fernet import Fernet, InvalidToken
    _HAS_FERNET = True
except ImportError:  # pragma: no cover - allows stdlib-only unit test environments
    Fernet = None  # type: ignore[assignment]
    InvalidToken = Exception  # type: ignore[assignment,misc]
    _HAS_FERNET = False


def derive_fernet_key(secret: str) -> bytes:
    """Turn an arbitrary passphrase or valid Fernet key into a 32-byte URL-safe base64 key."""
    raw = secret.strip().encode("utf-8")
    try:
        decoded = base64.urlsafe_b64decode(raw)
        if len(decoded) == 32:
            return raw
    except Exception:
        pass
    digest = hashlib.sha256(raw).digest()
    return base64.urlsafe_b64encode(digest)


class SessionCipher:
    """Encrypts and decrypts Telethon StringSession tokens before SQLite storage."""

    def __init__(self, key: str) -> None:
        self._enabled = bool(key and key.strip())
        self._fernet = None
        if self._enabled:
            if not _HAS_FERNET:
                raise RuntimeError(
                    "cryptography package is required when SESSION_ENCRYPTION_KEY is set. "
                    "Install requirements.txt."
                )
            self._fernet = Fernet(derive_fernet_key(key))
        else:
            logger.warning(
                "SESSION_ENCRYPTION_KEY is empty. Generate one with Fernet.generate_key() "
                "to encrypt stored Telegram sessions at rest."
            )

    @property
    def is_encrypted(self) -> bool:
        return self._fernet is not None

    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            return ""
        if self._fernet is None:
            return f"plain:{plaintext}"
        token = self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")
        return f"enc:{token}"

    def decrypt(self, stored: str) -> str:
        if not stored:
            return ""
        if stored.startswith("plain:"):
            return stored[len("plain:"):]
        if stored.startswith("enc:"):
            if self._fernet is None:
                raise ValueError(
                    "Cannot decrypt stored session without SESSION_ENCRYPTION_KEY in .env."
                )
            token = stored[len("enc:"):].encode("utf-8")
            try:
                return self._fernet.decrypt(token).decode("utf-8")
            except InvalidToken as exc:
                raise ValueError(
                    "SESSION_ENCRYPTION_KEY does not match the encrypted session data."
                ) from exc
        # Legacy raw session string support
        return stored


def mask_phone(phone: str) -> str:
    """Mask phone number for logs and admin tables (e.g. +91******3210)."""
    cleaned = (phone or "").strip()
    if len(cleaned) <= 5:
        return "***"
    return f"{cleaned[:3]}{'*' * max(3, len(cleaned) - 7)}{cleaned[-4:]}"


def redact_secret(value: str, visible_tail: int = 4) -> str:
    """Redact API keys or tokens safely for display."""
    cleaned = (value or "").strip()
    if not cleaned:
        return "not-set"
    if len(cleaned) <= visible_tail + 2:
        return "***"
    return f"{cleaned[:4]}...{cleaned[-visible_tail:]}"


def has_permission(
    user_id: int,
    super_owner_id: Optional[int],
    admin_ids: Iterable[int],
    sub_admin_perms: Optional[List[str]],
    required_perm: str = "any",
) -> bool:
    """Evaluate strict admin / sub-admin permission access."""
    if super_owner_id is not None and user_id == super_owner_id:
        return True
    if user_id in set(admin_ids):
        return True
    if sub_admin_perms is None:
        return False
    if required_perm == "any":
        return True
    if "all" in sub_admin_perms:
        return True
    return required_perm in sub_admin_perms
