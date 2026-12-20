"""Typed environment configuration loader with safe validation."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - stdlib fallback for minimal environments
    def load_dotenv(dotenv_path=None, override: bool = False, **_kwargs) -> bool:
        target = Path(dotenv_path) if dotenv_path else Path(".env")
        if not target.exists():
            return False
        for raw_line in target.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and (override or key not in os.environ):
                os.environ[key] = val
        return True


def _parse_bool(value: Optional[str], default: bool = False) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: Optional[str], default: int = 0) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        return int(value.strip())
    except ValueError:
        return default


def _parse_float(value: Optional[str], default: float = 0.0) -> float:
    if value is None or value.strip() == "":
        return default
    try:
        return float(value.strip())
    except ValueError:
        return default


def _parse_admin_ids(raw: Optional[str]) -> List[int]:
    if not raw:
        return []
    ids: List[int] = []
    for part in raw.replace(";", ",").split(","):
        cleaned = part.strip()
        if cleaned.isdigit() or (cleaned.startswith("-") and cleaned[1:].isdigit()):
            uid = int(cleaned)
            if uid not in ids:
                ids.append(uid)
    return ids


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings loaded strictly from environment variables."""

    bot_token: str
    api_id: int
    api_hash: str
    admin_ids: List[int] = field(default_factory=list)
    encryption_key: str = ""

    apinex_base_url: str = "https://api.apinex.bond/v1"
    apinex_api_key: str = ""
    apinex_model: str = "free/deepseek-v4.1-flash"
    apinex_tag_model: str = ""

    database_path: str = "data/bot.sqlite3"
    default_timezone: str = "Asia/Kolkata"
    default_start_animation: bool = True
    default_global_dm_reply: str = (
        "Abhi thoda busy hoon yaar, thodi der me reply karta hoon! (AI-controlled account)"
    )
    default_dm_cooldown_hours: int = 12
    default_max_bot_exchanges: int = 2
    default_debounce_seconds: float = 4.5
    log_channel_id: Optional[int] = None
    premium_emoji_packs: List[str] = field(default_factory=list)
    welcome_sticker_id: str = ""
    done_sticker_id: str = ""

    @property
    def super_owner_id(self) -> Optional[int]:
        return self.admin_ids[0] if self.admin_ids else None

    @property
    def effective_tag_model(self) -> str:
        return self.apinex_tag_model.strip() or self.apinex_model.strip()

    @property
    def normalized_base_url(self) -> str:
        return self.apinex_base_url.rstrip("/")

    def validate_for_runtime(self) -> List[str]:
        """Return a list of configuration errors preventing bot startup."""
        errors: List[str] = []
        if not self.bot_token or "YOUR_TELEGRAM_BOT_TOKEN" in self.bot_token:
            errors.append("BOT_TOKEN is missing or still a placeholder in .env")
        if self.api_id <= 0:
            errors.append("API_ID must be a positive integer from https://my.telegram.org")
        if not self.api_hash or "your_telegram_api_hash" in self.api_hash:
            errors.append("API_HASH is missing or still a placeholder in .env")
        if not self.admin_ids:
            errors.append("ADMIN_IDS must contain at least one numeric Telegram user ID")
        return errors


def load_settings(env_path: Optional[str] = None) -> Settings:
    """Load settings from an optional .env file and process environment."""
    if env_path:
        load_dotenv(env_path, override=False)
    else:
        default_env = Path(__file__).resolve().parent.parent / ".env"
        if default_env.exists():
            load_dotenv(default_env, override=False)
        else:
            load_dotenv(override=False)

    raw_log_ch = os.getenv("LOG_CHANNEL_ID", "").strip()
    log_ch: Optional[int] = None
    if raw_log_ch and (raw_log_ch.isdigit() or (raw_log_ch.startswith("-") and raw_log_ch[1:].isdigit())):
        log_ch = int(raw_log_ch)

    return Settings(
        bot_token=os.getenv("BOT_TOKEN", "").strip(),
        api_id=_parse_int(os.getenv("API_ID"), 0),
        api_hash=os.getenv("API_HASH", "").strip(),
        admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS")),
        encryption_key=os.getenv("SESSION_ENCRYPTION_KEY", "").strip(),
        apinex_base_url=os.getenv("APINEX_BASE_URL", "https://api.apinex.bond/v1").strip(),
        apinex_api_key=os.getenv("APINEX_API_KEY", "").strip(),
        apinex_model=os.getenv("APINEX_MODEL", "free/deepseek-v4.1-flash").strip(),
        apinex_tag_model=os.getenv("APINEX_TAG_MODEL", "").strip(),
        database_path=os.getenv("DATABASE_PATH", "data/bot.sqlite3").strip(),
        default_timezone=os.getenv("DEFAULT_TIMEZONE", "Asia/Kolkata").strip(),
        default_start_animation=_parse_bool(os.getenv("DEFAULT_START_ANIMATION"), True),
        default_global_dm_reply=os.getenv(
            "DEFAULT_GLOBAL_DM_REPLY",
            "Abhi thoda busy hoon yaar, thodi der me reply karta hoon! (AI-controlled account)",
        ).strip(),
        default_dm_cooldown_hours=max(1, _parse_int(os.getenv("DEFAULT_DM_COOLDOWN_HOURS"), 12)),
        default_max_bot_exchanges=max(1, _parse_int(os.getenv("DEFAULT_MAX_BOT_EXCHANGES"), 2)),
        default_debounce_seconds=max(1.0, _parse_float(os.getenv("DEFAULT_DEBOUNCE_SECONDS"), 4.5)),
        log_channel_id=log_ch,
        premium_emoji_packs=[
            p.strip() for p in os.getenv("PREMIUM_EMOJI_PACKS", "").split(",") if p.strip()
        ],
        welcome_sticker_id=os.getenv("WELCOME_STICKER_ID", "").strip(),
        done_sticker_id=os.getenv("DONE_STICKER_ID", "").strip(),
    )
