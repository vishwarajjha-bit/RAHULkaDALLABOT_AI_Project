"""Semantic Telegram Premium Custom Emoji & Sticker Registry.

Strictly matches imported Telegram custom emojis to UI slots by their ACTUAL
base Unicode emoji meaning (never blindly assigns random emojis to unrelated
buttons!). Admins can also bind a specific custom emoji to any exact slot.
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

# UI Slot -> Strict meaning-equivalent Unicode emojis (normalized without VS16)
SEMANTIC_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "brand": ("🤖", "👾", "🧠", "🦾"),
    "spark": ("✨", "🌟", "💫", "⭐", "🌠"),
    "fire": ("🔥", "💥", "🌋", "🧨"),
    "crown": ("👑", "🏆", "🥇", "🎖"),
    "gem": ("💎", "💠", "🔷", "🔮", "🪙"),
    "online": ("🟢", "💚", "🟩", "🔋"),
    "offline": ("🔴", "🟥", "⛔", "📴"),
    "add": ("➕", "🆕", "📥", "✚"),
    "accounts": ("👥", "👤", "🧑‍🤝‍🧑", "🫂", "👨‍👩‍👧"),
    "rocket": ("🚀", "🛫", "✈", "🛸", "☄"),
    "schedule": ("⏰", "⏱", "⏳", "⌛", "🕒", "📅", "🗓"),
    "dm": ("💬", "💌", "✉", "📨", "📩", "🗨"),
    "anim": ("🪄", "🎆", "🎇", "🎨", "🌈"),
    "backup": ("💾", "💿", "🗄", "📦", "📁", "🗂"),
    "admin": ("🛡", "🔒", "👮", "⚖"),
    "pause": ("⏸", "⏹", "🔕", "💤"),
    "resume": ("▶", "⏩", "🔔", "🎬"),
    "refresh": ("🔄", "🔁", "🔃", "🔃"),
    "stop": ("🛑", "🚫", "✋", "🚨"),
    "back": ("🔙", "⬅", "◀", "↩"),
    "home": ("🏠", "🏡", "🏘"),
    "check": ("✅", "✔", "☑", "👍"),
    "cancel": ("❌", "✖", "❎", "👎"),
    "warn": ("⚠", "❗", "‼", "❕"),
    "ghost": ("👻", "🫥", "🕶", "🕵"),
    "pin": ("📌", "📍", "📎", "🔖"),
    "trash": ("🗑", "🧹", "🔥"),
    "persona": ("🎭", "🤡", "🦊", "🦁", "🐼"),
    "emoji": ("😎", "😜", "😄", "😁", "🥳", "🤪"),
    "group": ("📂", "📁", "🗂", "📚"),
    "media": ("🖼", "📸", "📷", "🎥", "🎞"),
    "link": ("🔗", "🌐", "🔌"),
    "log": ("📋", "📝", "📄", "📜", "🧾"),
    "restore": ("♻", "🔄", "🩺"),
    "key": ("🔐", "🔑", "🗝", "🔒"),
    "bolt": ("⚡", "🌩", "🔋", "💢"),
    "chat": ("💭", "🗨", "💬", "🗣"),
    "target": ("🎯", "🏹", "📍"),
    "speed": ("🏎", "💨", "⚡", "🐆"),
    "turtle": ("🐢", "🐌", "🦥"),
}

# Friendly labels for the manual single-slot binder UI
SLOT_LABELS: Dict[str, str] = {
    "brand": "Bot Title / Brand",
    "spark": "Spark / Highlights",
    "add": "Add Account",
    "accounts": "Accounts List",
    "rocket": "Revive & Tag GC",
    "schedule": "Schedules",
    "dm": "DM Auto-Reply",
    "anim": "Start Animation",
    "backup": "Backup & Restore",
    "admin": "Security / Admin Note",
    "crown": "Sub-Admins",
    "pause": "Pause All AI",
    "resume": "Resume All AI",
    "stop": "STOP TAGGING",
    "refresh": "Refresh Button",
    "home": "Home / Dashboard",
    "check": "Success / Confirm",
    "cancel": "Cancel Button",
    "ghost": "Emoji Ghost Tag",
    "pin": "Auto-Pin",
    "trash": "Delete / Clear",
    "fire": "APInex Model",
    "gem": "Premium Menu",
    "bolt": "Subtitle Accent",
    "chat": "Active Groups",
}


def _normalize_emoji(value: str) -> str:
    """Strip variation selectors (FE0F/FE0E) so '⚠️' matches '⚠' reliably."""
    return (value or "").replace("\ufe0f", "").replace("\ufe0e", "").strip()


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
            encoded = text.encode("utf-16-le")
            fb = encoded[offset * 2 : (offset + length) * 2].decode("utf-16-le", errors="ignore") or ""
            if fb:
                results.append((fb, str(ent["custom_emoji_id"])))
    seen = set()
    unique: List[Tuple[str, str]] = []
    for fb, eid in results:
        if eid not in seen:
            seen.add(eid)
            unique.append((fb, eid))
    return unique


class EmojiRegistry:
    """In-memory + SQLite-backed store of semantically matched Telegram custom emoji IDs."""

    def __init__(self, db: Any = None, default_packs: Optional[List[str]] = None) -> None:
        self.db = db
        self.default_packs = list(default_packs or [])
        self.slot_ids: Dict[str, str] = {}          # slot_name -> real custom_emoji_id
        self.pool: List[Tuple[str, str]] = []       # [(base_unicode, custom_emoji_id), ...]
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
        await self.db.set_setting("premium_emoji_pool", json.dumps(self.pool[:300]))
        await self.db.set_setting("welcome_sticker_id", self.welcome_sticker_id)
        await self.db.set_setting("done_sticker_id", self.done_sticker_id)

    def add_pairs(self, pairs: List[Tuple[str, str]]) -> Dict[str, int]:
        """Store real custom emoji IDs and bind ONLY semantically matching UI slots."""
        existing_ids = {eid for _fb, eid in self.pool}
        added = 0
        matched_slots = 0

        for fb, eid in pairs:
            if not eid or not str(eid).isdigit():
                continue
            eid_s = str(eid)
            norm_fb = _normalize_emoji(fb)
            if eid_s not in existing_ids:
                self.pool.append((fb, eid_s))
                existing_ids.add(eid_s)
                added += 1

            if not norm_fb:
                continue

            # Pass 1: exact base emoji match
            for slot, default_uni in DEFAULT_EMOJIS.items():
                if slot not in self.slot_ids and _normalize_emoji(default_uni) == norm_fb:
                    self.slot_ids[slot] = eid_s
                    matched_slots += 1

            # Pass 2: curated semantic synonym match (e.g. 📦 -> backup, 🏆 -> crown)
            for slot, synonyms in SEMANTIC_SYNONYMS.items():
                if slot not in self.slot_ids:
                    norm_syns = {_normalize_emoji(s) for s in synonyms}
                    if norm_fb in norm_syns:
                        self.slot_ids[slot] = eid_s
                        matched_slots += 1

        return {"added": added, "matched_slots": matched_slots}

    def match_pool_semantically(self) -> int:
        """Re-run strict semantic matching over the existing pool (no random assignments!)."""
        res = self.add_pairs(list(self.pool))
        return res["matched_slots"]

    def set_slot(self, slot: str, custom_emoji_id: str, base_emoji: str = "") -> bool:
        """Manually pin an exact custom_emoji_id to a specific UI slot."""
        if slot not in DEFAULT_EMOJIS or not str(custom_emoji_id).isdigit():
            return False
        eid_s = str(custom_emoji_id)
        self.slot_ids[slot] = eid_s
        if all(existing != eid_s for _fb, existing in self.pool):
            self.pool.append((base_emoji or DEFAULT_EMOJIS[slot], eid_s))
        return True

    def clear_slot(self, slot: str) -> None:
        self.slot_ids.pop(slot, None)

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
        """Render <tg-emoji emoji-id='...'>...</tg-emoji> when slot has a verified semantic match."""
        fb = custom_fallback or self.get_unicode(slot)
        eid = self.get_id(slot)
        if eid:
            return f'<tg-emoji emoji-id="{html.escape(eid)}">{html.escape(fb)}</tg-emoji>'
        return fb

    def render_rich_span(self, slot: str, custom_fallback: Optional[str] = None) -> Dict[str, Any]:
        fb = custom_fallback or self.get_unicode(slot)
        eid = self.get_id(slot)
        if eid:
            return {"type": "custom_emoji", "custom_emoji_id": eid, "text": fb}
        return {"type": "text", "text": fb}

    def render_button_props(self, slot: str) -> Tuple[str, Optional[str]]:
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
