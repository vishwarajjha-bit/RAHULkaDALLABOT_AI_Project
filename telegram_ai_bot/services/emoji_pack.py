"""Premium Custom Emoji & Sticker Registry with real Telegram Bot API extraction.

Never fabricates fake 64-bit Telegram custom_emoji_id numbers.
Instead, it:
1. Ships expressive Unicode emoji defaults for every UI slot so the bot looks
   vibrant immediately on all Telegram clients.
2. Lets admins auto-import REAL custom_emoji_id values from any Telegram emoji
   pack (t.me/addemoji/...), sticker pack (t.me/addstickers/...), or forwarded
   message containing premium emojis/stickers — saved in SQLite and applied
   everywhere (inline buttons, Rich Messages, HTML fallbacks, and welcome/done stickers).
"""

from __future__ import annotations

import html
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# UI Slot -> Default vibrant Unicode emoji fallback
DEFAULT_EMOJIS: Dict[str, str] = {
    "brand": "🤖",
    "spark": "✨",
    "fire": "🔥",
    "crown": "👑",
    "gem": "💎",
    "online": "🟢",
    "offline": "🔴",
    "add": "➕",
    "accounts": "👥",
    "rocket": "🚀",
    "schedule": "⏰",
    "dm": "💬",
    "anim": "🪄",
    "backup": "💾",
    "admin": "🛡️",
    "pause": "⏸",
    "resume": "▶️",
    "refresh": "🔄",
    "stop": "🛑",
    "back": "🔙",
    "home": "🏠",
    "check": "✅",
    "cancel": "❌",
    "warn": "⚠️",
    "ghost": "👻",
    "pin": "📌",
    "trash": "🗑️",
    "persona": "🎭",
    "emoji": "😎",
    "group": "📂",
    "media": "🖼️",
    "link": "🔗",
    "log": "📋",
    "restore": "♻️",
    "key": "🔐",
    "bolt": "⚡",
    "chat": "💭",
    "target": "🎯",
    "speed": "🏎️",
    "turtle": "🐢",
}


def extract_pack_short_name(raw_input: str) -> Optional[str]:
    """Extract sticker/emoji pack short name from a Telegram link or raw slug."""
    cleaned = (raw_input or "").strip()
    if not cleaned:
        return None
    m = re.search(r"t\.me/(?:addemoji|addstickers)/([A-Za-z0-9_]+)", cleaned, flags=re.IGNORECASE)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_]{3,64}", cleaned):
        return cleaned
    return None


def extract_custom_emojis_from_message(message: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Extract real (fallback_emoji, custom_emoji_id) pairs from a Bot API Message dict."""
    results: List[Tuple[str, str]] = []
    text = str(message.get("text") or message.get("caption") or "")
    entities = list(message.get("entities") or message.get("caption_entities") or [])
    for ent in entities:
        if ent.get("type") == "custom_emoji" and ent.get("custom_emoji_id"):
            offset = int(ent.get("offset", 0))
            length = int(ent.get("length", 1))
            # UTF-16 safe slice fallback for standard emoji char
            encoded = text.encode("utf-16-le")
            fb = encoded[offset * 2 : (offset + length) * 2].decode("utf-16-le", errors="ignore") or "✨"
            results.append((fb, str(ent["custom_emoji_id"])))
    # Also dedupe preserving order
    seen = set()
    unique: List[Tuple[str, str]] = []
    for fb, eid in results:
        if eid not in seen:
            seen.add(eid)
            unique.append((fb, eid))
    return unique


class EmojiRegistry:
    """In-memory + SQLite-backed store of real Telegram premium custom emoji IDs & sticker IDs."""

    def __init__(self, db: Any = None, default_packs: Optional[List[str]] = None) -> None:
        self.db = db
        self.default_packs = list(default_packs or [])
        self.slot_ids: Dict[str, str] = {}          # slot_name -> real custom_emoji_id
        self.pool: List[Tuple[str, str]] = []       # [(fallback_unicode, custom_emoji_id), ...]
        self.welcome_sticker_id: str = ""
        self.done_sticker_id: str = ""

    async def load(self) -> None:
        if self.db is None:
            return
        raw_slots = await self.db.get_setting("premium_emoji_slots", "{}")
        raw_pool = await self.db.get_setting("premium_emoji_pool", "[]")
        try:
            self.slot_ids = {str(k): str(v) for k, v in json.loads(raw_slots or "{}").items()}
        except Exception:
            self.slot_ids = {}
        try:
            self.pool = [(str(a), str(b)) for a, b in json.loads(raw_pool or "[]")]
        except Exception:
            self.pool = []
        self.welcome_sticker_id = await self.db.get_setting("welcome_sticker_id", "") or ""
        self.done_sticker_id = await self.db.get_setting("done_sticker_id", "") or ""

    async def save(self) -> None:
        if self.db is None:
            return
        await self.db.set_setting("premium_emoji_slots", json.dumps(self.slot_ids))
        await self.db.set_setting("premium_emoji_pool", json.dumps(self.pool[:200]))
        await self.db.set_setting("welcome_sticker_id", self.welcome_sticker_id)
        await self.db.set_setting("done_sticker_id", self.done_sticker_id)

    def add_pairs(self, pairs: List[Tuple[str, str]]) -> int:
        """Register real (fallback_emoji, custom_emoji_id) pairs and auto-map matching UI slots."""
        existing_ids = {eid for _fb, eid in self.pool}
        added = 0
        for fb, eid in pairs:
            if not eid or not str(eid).isdigit():
                continue
            eid_s = str(eid)
            if eid_s not in existing_ids:
                self.pool.append((fb, eid_s))
                existing_ids.add(eid_s)
                added += 1
            # Auto-bind any UI slot whose Unicode fallback matches
            for slot, default_uni in DEFAULT_EMOJIS.items():
                if default_uni == fb and slot not in self.slot_ids:
                    self.slot_ids[slot] = eid_s
        return added

    def auto_fill_slots_from_pool(self) -> int:
        """Fill unbound UI slots cyclically from the imported premium pool for maximum flair."""
        if not self.pool:
            return 0
        bound = 0
        for idx, slot in enumerate(DEFAULT_EMOJIS.keys()):
            if slot not in self.slot_ids:
                self.slot_ids[slot] = self.pool[idx % len(self.pool)][1]
                bound += 1
        return bound

    async def clear(self) -> None:
        self.slot_ids.clear()
        self.pool.clear()
        self.welcome_sticker_id = ""
        self.done_sticker_id = ""
        await self.save()

    def get_id(self, slot: str) -> Optional[str]:
        return self.slot_ids.get(slot)

    def get_unicode(self, slot: str) -> str:
        return DEFAULT_EMOJIS.get(slot, "✨")

    def render_html(self, slot: str, custom_fallback: Optional[str] = None) -> str:
        """Render <tg-emoji emoji-id='...'>...</tg-emoji> when real ID exists, else vibrant Unicode."""
        fb = custom_fallback or self.get_unicode(slot)
        eid = self.get_id(slot)
        if eid:
            return f'<tg-emoji emoji-id="{html.escape(eid)}">{html.escape(fb)}</tg-emoji>'
        return fb

    def render_rich_span(self, slot: str, custom_fallback: Optional[str] = None) -> Dict[str, Any]:
        """Return a Bot API 10.1+ RichText element (custom_emoji if bound, else text)."""
        fb = custom_fallback or self.get_unicode(slot)
        eid = self.get_id(slot)
        if eid:
            return {"type": "custom_emoji", "custom_emoji_id": eid, "text": fb}
        return {"type": "text", "text": fb}

    def render_button_props(self, slot: str) -> Tuple[str, Optional[str]]:
        """Return (label_prefix_unicode, icon_custom_emoji_id)."""
        eid = self.get_id(slot)
        if eid:
            return ("", eid)
        return (f"{self.get_unicode(slot)} ", None)

    def summary(self) -> Dict[str, int]:
        return {
            "pool_size": len(self.pool),
            "bound_slots": len(self.slot_ids),
            "total_slots": len(DEFAULT_EMOJIS),
            "welcome_sticker": 1 if self.welcome_sticker_id else 0,
            "done_sticker": 1 if self.done_sticker_id else 0,
        }
