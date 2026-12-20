"""Shared runtime dependency container and per-admin conversation state."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from config.settings import Settings
from core.database import Database
from core.security import SessionCipher, has_permission
from engine.account_manager import AccountManager
from engine.tagger import TaggingEngine
from services.apinex_client import APInexClient
from services.backup_service import BackupService
from services.bot_api import BotAPI
from services.emoji_pack import EmojiRegistry


@dataclass
class AppContext:
    settings: Settings
    db: Database
    cipher: SessionCipher
    bot: BotAPI
    ai: APInexClient
    backup: BackupService
    accounts: AccountManager
    tagger: TaggingEngine
    emojis: EmojiRegistry = field(default_factory=EmojiRegistry)

    states: Dict[int, str] = field(default_factory=dict)
    drafts: Dict[int, Dict[str, Any]] = field(default_factory=dict)

    async def is_allowed(self, user_id: int, perm: str = "any") -> bool:
        sub_perms = await self.db.get_sub_admin_perms(user_id)
        return has_permission(
            user_id=user_id,
            super_owner_id=self.settings.super_owner_id,
            admin_ids=self.settings.admin_ids,
            sub_admin_perms=sub_perms,
            required_perm=perm,
        )

    def clear_state(self, user_id: int) -> None:
        self.states.pop(user_id, None)

    def draft(self, user_id: int) -> Dict[str, Any]:
        return self.drafts.setdefault(user_id, {})

    async def get_bool_setting(self, key: str, default: bool) -> bool:
        raw = await self.db.get_setting(key, "1" if default else "0")
        return str(raw).lower() in {"1", "true", "yes", "on"}

    def is_super_owner(self, user_id: int) -> bool:
        return self.settings.super_owner_id == user_id
