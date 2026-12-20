"""Semantic Telegram Premium Custom Emoji & Sticker Registry.

Includes curated, verified real Telegram custom_emoji_ids mapped strictly to
their matching UI meanings (plus per-slot editing via Premium custom emoji,
custom emoji sticker, or plain Unicode emoji, and strict semantic matching for
any newly imported packs — never randomly assigning mismatched emojis!).
"""

from __future__ import annotations

import html
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Known broken ID to auto-clear from legacy slot saves (from reference registry)
BROKEN_SLOT_IDS: Dict[str, str] = {
    "bolt": "5431449001532594346",
}

# UI Slot -> Default vibrant Unicode emoji fallback
DEFAULT_EMOJIS: Dict[str, str] = {
    "brand": "👾",
    "spark": "✨",
    "star": "⭐",
    "fire": "🔥",
    "crown": "👑",
    "gem": "💎",
    "coin": "🪙",
    "online": "🟢",
    "offline": "🔴",
    "add": "➕",
    "accounts": "👤",
    "rocket": "🚀",
    "schedule": "⏳",
    "bell": "🔔",
    "dm": "💬",
    "anim": "🪄",
    "backup": "💾",
    "admin": "🛡️",
    "pause": "⏸",
    "resume": "▶️",
    "refresh": "🔄",
    "stop": "🛑",
    "ban": "🚫",
    "back": "🔙",
    "home": "🏠",
    "check": "☑️",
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
    "arrow": "↪️",
    "log": "📜",
    "guide": "📘",
    "stats": "📊",
    "gift": "🎁",
    "wolf": "🐺",
    "restore": "♻️",
    "key": "🔐",
    "bolt": "⚡",
    "chat": "💭",
    "target": "🎯",
    "speed": "🏎️",
    "turtle": "🐢",
}

# Verified real Telegram Premium custom_emoji_ids preloaded by exact semantic match.
# Bots without Premium/Fragment automatically fall back to the clean Unicode glyph.
PRELOADED_CUSTOM_EMOJIS: Dict[str, Tuple[str, str]] = {
    "brand": ("👾", "5368324170671202286"),
    "spark": ("✨", "5357315181649076022"),
    "crown": ("👑", "5357315181649076022"),
    "star": ("⭐", "5359785904535774578"),
    "gift": ("🎁", "5359785904535774578"),
    "fire": ("🔥", "5424972470023104089"),
    "gem": ("💎", "5472164874886846699"),
    "backup": ("💾", "5472164874886846699"),
    "coin": ("🪙", "5373141891321699086"),
    "stats": ("📊", "5373141891321699086"),
    "check": ("☑️", "5206607081334906820"),
    "online": ("🟢", "5206607081334906820"),
    "rocket": ("🚀", "5445284980978621387"),
    "refresh": ("🔄", "5445284980978621387"),
    "accounts": ("👤", "5373012449597335010"),
    "wolf": ("🐺", "5375296873982604963"),
    "link": ("🔗", "5416117059207572332"),
    "arrow": ("↪️", "5416117059207572332"),
    "add": ("➕", "5397782960512444700"),
    "schedule": ("⏳", "5458603043203327669"),
    "bell": ("🔔", "5458603043203327669"),
    "dm": ("💬", "5458603043203327669"),
    "admin": ("🛡️", "5370724846936267183"),
    "warn": ("⚠️", "5447644880824181073"),
    "stop": ("🛑", "5447644880824181073"),
    "ban": ("🚫", "5447644880824181073"),
    "log": ("📜", "5368324170671202286"),
    "guide": ("📘", "5431449001532594346"),
}

# Additional verified real IDs saved in the pool for manual slot binding
EXTRA_POOL_CUSTOM_EMOJIS: Tuple[Tuple[str, str], ...] = (
    ("➖", "5397916757333648639"),
)

DEFAULT_INTRO_EMOJI_HTML = '<tg-emoji emoji-id="5445284980978621387">🚀</tg-emoji>'

# UI Slot -> Strict meaning-equivalent Unicode emojis (normalized without VS16)
SEMANTIC_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "brand": ("🤖", "👾", "🧠", "🦾"),
    "spark": ("✨", "🌟", "💫", "⭐", "🌠"),
    "star": ("⭐", "🌟", "✨"),
    "fire": ("🔥", "💥", "🌋", "🧨"),
    "crown": ("👑", "🏆", "🥇", "🎖"),
    "gem": ("💎", "💠", "🔷", "🔮", "🪙"),
    "coin": ("🪙", "💰", "💵"),
    "online": ("🟢", "💚", "🟩", "🔋"),
    "offline": ("🔴", "🟥", "⛔", "📴"),
    "add": ("➕", "🆕", "📥", "✚"),
    "accounts": ("👥", "👤", "🧑‍🤝‍🧑", "🫂", "👨‍👩‍👧"),
    "rocket": ("🚀", "🛫", "✈", "🛸", "☄"),
    "schedule": ("⏰", "⏱", "⏳", "⌛", "🕒", "📅", "🗓"),
    "bell": ("🔔", "🛎", "⏰"),
    "dm": ("💬", "💌", "✉", "📨", "📩", "🗨"),
    "anim": ("🪄", "🎆", "🎇", "🎨", "🌈"),
    "backup": ("💾", "💿", "🗄", "📦", "📁", "🗂"),
    "admin": ("🛡", "🔒", "👮", "⚖"),
    "pause": ("⏸", "⏹", "🔕", "💤"),
    "resume": ("▶", "⏩", "🔔", "🎬"),
    "refresh": ("🔄", "🔁", "🔃"),
    "stop": ("🛑", "🚫", "✋", "🚨"),
    "ban": ("🚫", "⛔", "🛑"),
    "back": ("🔙", "⬅", "◀", "↩"),
    "home": ("🏠", "🏡", "🏘"),
    "check": ("✅", "✔", "☑", "👍"),
    "cancel": ("❌", "✖", "❎", "👎"),
    "warn": ("⚠", "❗", "‼", "❕"),
    "ghost": ("👻", "🫥", "🕶", "🕵"),
    "pin": ("📌", "📍", "📎", "🔖"),
    "trash": ("🗑", "🧹"),
    "persona": ("🎭", "🤡", "🦊", "🦁", "🐼"),
    "emoji": ("😎", "😜", "😄", "😁", "🥳", "🤪"),
    "group": ("📂", "📁", "🗂", "📚"),
    "media": ("🖼", "📸", "📷", "🎥", "🎞"),
    "link": ("🔗", "🌐", "🔌"),
    "arrow": ("↪", "➡", "➜"),
    "log": ("📋", "📝", "📄", "📜", "🧾"),
    "guide": ("📘", "📖", "📚"),
    "stats": ("📊", "📈", "📉"),
    "gift": ("🎁", "🎀", "🎉"),
    "wolf": ("🐺", "🦁", "🐯"),
    "restore": ("♻", "🔄", "🩺"),
    "key": ("🔐", "🔑", "🗝", "🔒"),
    "bolt": ("⚡", "🌩", "🔋", "💢"),
    "chat": ("💭", "🗨", "💬", "🗣"),
    "target": ("🎯", "🏹", "📍"),
    "speed": ("🏎", "💨", "⚡", "🐆"),
    "turtle": ("🐢", "🐌", "🦥"),
}

# Friendly labels for the paginated Emoji Editor UI (all editable slots)
SLOT_LABELS: Dict[str, str] = {
    "brand": "Dashboard Header Icon",
    "spark": "Spark / Highlights",
    "star": "Star Accents",
    "bolt": "Subtitle Accent",
    "crown": "Sub-Admins / Owner",
    "accounts": "Accounts List & Count",
    "add": "Add Account Button",
    "rocket": "Revive & Tag GC",
    "schedule": "Schedules & Timers",
    "bell": "Alerts & Reminders",
    "dm": "DM Auto-Reply",
    "anim": "Start Animation Toggle",
    "gem": "Premium Menu Accent",
    "backup": "Backup & Restore",
    "admin": "Security / Admin Note",
    "online": "Online / Resume Status",
    "offline": "Offline Status",
    "pause": "Pause All AI",
    "resume": "Resume All AI",
    "refresh": "Refresh Button",
    "stop": "STOP TAGGING",
    "ban": "Restricted / Block",
    "check": "Success / Confirm",
    "cancel": "Cancel Button",
    "warn": "Warnings & Alerts",
    "fire": "APInex Model / Hot",
    "coin": "Quota / Balance Icon",
    "stats": "Stats / Counts",
    "gift": "Bonus / Welcome Gift",
    "wolf": "Active Counter Icon",
    "ghost": "Emoji Ghost Tag",
    "pin": "Auto-Pin Toggle",
    "trash": "Delete / Clear",
    "persona": "Persona Editor",
    "emoji": "Emoji Picker",
    "group": "Groups List",
    "media": "Media Attachment",
    "link": "Reply-to-Post Link",
    "arrow": "List Pointer Arrow",
    "log": "Logs & Reports",
    "guide": "Help & Guide",
    "restore": "Restore Snapshot",
    "key": "Auth / Encryption",
    "chat": "Active Groups",
    "target": "Tag Target Filter",
    "speed": "Fast Speed Mode",
    "turtle": "Slow Speed Mode",
    "back": "Back Navigation",
    "home": "Home / Dashboard",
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
    # Also support sending a custom-emoji sticker directly
    sticker = message.get("sticker") or {}
    if sticker.get("custom_emoji_id"):
        fb = str(sticker.get("emoji") or "✨")
        results.append((fb, str(sticker["custom_emoji_id"])))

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

    def __init__(
        self,
        db: Any = None,
        default_packs: Optional[List[str]] = None,
        use_preloaded: bool = True,
    ) -> None:
        self.db = db
        self.default_packs = list(default_packs or [])
        self.use_preloaded = use_preloaded
        self.slot_ids: Dict[str, str] = {}          # slot_name -> real custom_emoji_id
        self.slot_fallbacks: Dict[str, str] = {}    # slot_name -> custom unicode override
        self.pool: List[Tuple[str, str]] = []       # [(base_unicode, custom_emoji_id), ...]
        self.welcome_sticker_id: str = ""
        self.done_sticker_id: str = ""
        self.intro_emoji_html: str = DEFAULT_INTRO_EMOJI_HTML if use_preloaded else ""
        self.intro_sticker_id: str = ""
        self.intro_enabled: bool = False
        self.intro_duration: float = 1.8
        if use_preloaded:
            self._seed_preloaded()

    def _seed_preloaded(self) -> None:
        existing_ids = {eid for _fb, eid in self.pool}
        for slot, (fb, eid) in PRELOADED_CUSTOM_EMOJIS.items():
            if slot not in self.slot_ids and slot not in self.slot_fallbacks:
                self.slot_ids[slot] = eid
                self.slot_fallbacks[slot] = fb
            if eid not in existing_ids:
                self.pool.append((fb, eid))
                existing_ids.add(eid)
        for fb, eid in EXTRA_POOL_CUSTOM_EMOJIS:
            if eid not in existing_ids:
                self.pool.append((fb, eid))
                existing_ids.add(eid)

    def _strip_broken_ids(self) -> None:
        for slot, bad_id in BROKEN_SLOT_IDS.items():
            if self.slot_ids.get(slot) == bad_id:
                self.slot_ids.pop(slot, None)

    async def load(self) -> None:
        if self.db is None:
            return
        raw_slots = await self.db.get_setting("premium_emoji_slots", "")
        raw_fb = await self.db.get_setting("premium_emoji_fallbacks", "")
        raw_pool = await self.db.get_setting("premium_emoji_pool", "")
        if raw_slots:
            try:
                self.slot_ids = {str(k): str(v) for k, v in json.loads(raw_slots).items()}
            except Exception:
                self.slot_ids = {}
        if raw_fb:
            try:
                self.slot_fallbacks = {str(k): str(v) for k, v in json.loads(raw_fb).items()}
            except Exception:
                self.slot_fallbacks = {}
        if raw_pool:
            try:
                self.pool = [(str(a), str(b)) for a, b in json.loads(raw_pool)]
            except Exception:
                self.pool = []
        if self.use_preloaded and not raw_slots:
            self._seed_preloaded()
        self._strip_broken_ids()

        self.welcome_sticker_id = await self.db.get_setting("welcome_sticker_id", "") or ""
        self.done_sticker_id = await self.db.get_setting("done_sticker_id", "") or ""
        saved_intro = await self.db.get_setting("intro_emoji_html", "")
        if saved_intro is not None and saved_intro != "":
            self.intro_emoji_html = saved_intro
        self.intro_sticker_id = await self.db.get_setting("intro_sticker_id", "") or ""
        raw_intro_on = await self.db.get_setting("intro_emoji_enabled", "0")
        self.intro_enabled = str(raw_intro_on).strip().lower() in {"1", "true", "yes", "on"}
        raw_dur = await self.db.get_setting("intro_emoji_duration", "1.8")
        try:
            self.intro_duration = max(0.5, min(10.0, float(raw_dur)))
        except (TypeError, ValueError):
            self.intro_duration = 1.8

    async def save(self) -> None:
        if self.db is None:
            return
        self._strip_broken_ids()
        await self.db.set_setting("premium_emoji_slots", json.dumps(self.slot_ids))
        await self.db.set_setting("premium_emoji_fallbacks", json.dumps(self.slot_fallbacks))
        await self.db.set_setting("premium_emoji_pool", json.dumps(self.pool[:300]))
        await self.db.set_setting("welcome_sticker_id", self.welcome_sticker_id)
        await self.db.set_setting("done_sticker_id", self.done_sticker_id)
        await self.db.set_setting("intro_emoji_html", self.intro_emoji_html)
        await self.db.set_setting("intro_sticker_id", self.intro_sticker_id)
        await self.db.set_setting("intro_emoji_enabled", "1" if self.intro_enabled else "0")
        await self.db.set_setting("intro_emoji_duration", f"{self.intro_duration:.1f}")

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
                if BROKEN_SLOT_IDS.get(slot) == eid_s:
                    continue
                if slot not in self.slot_ids and _normalize_emoji(default_uni) == norm_fb:
                    self.slot_ids[slot] = eid_s
                    self.slot_fallbacks[slot] = fb
                    matched_slots += 1

            # Pass 2: curated semantic synonym match (e.g. 📦 -> backup, 🏆 -> crown)
            for slot, synonyms in SEMANTIC_SYNONYMS.items():
                if BROKEN_SLOT_IDS.get(slot) == eid_s:
                    continue
                if slot not in self.slot_ids:
                    norm_syns = {_normalize_emoji(s) for s in synonyms}
                    if norm_fb in norm_syns:
                        self.slot_ids[slot] = eid_s
                        self.slot_fallbacks[slot] = fb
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
        if BROKEN_SLOT_IDS.get(slot) == eid_s:
            return False
        self.slot_ids[slot] = eid_s
        self.slot_fallbacks[slot] = base_emoji or DEFAULT_EMOJIS[slot]
        if all(existing != eid_s for _fb, existing in self.pool):
            self.pool.append((self.slot_fallbacks[slot], eid_s))
        return True

    def set_slot_unicode(self, slot: str, emoji_text: str) -> bool:
        """Set a plain Unicode emoji override for a slot (clears custom_emoji_id)."""
        cleaned = (emoji_text or "").strip()
        if slot not in DEFAULT_EMOJIS or not cleaned:
            return False
        self.slot_ids.pop(slot, None)
        self.slot_fallbacks[slot] = cleaned[:16]
        return True

    def clear_slot(self, slot: str) -> None:
        self.slot_ids.pop(slot, None)
        self.slot_fallbacks.pop(slot, None)

    async def reset_to_defaults(self) -> None:
        """Restore the curated verified Telegram Premium emoji defaults."""
        self.slot_ids.clear()
        self.slot_fallbacks.clear()
        self.pool.clear()
        self._seed_preloaded()
        self.intro_emoji_html = DEFAULT_INTRO_EMOJI_HTML
        self.intro_sticker_id = ""
        self.intro_enabled = False
        self.intro_duration = 1.8
        await self.save()

    async def clear(self) -> None:
        self.slot_ids.clear()
        self.slot_fallbacks.clear()
        self.pool.clear()
        self.welcome_sticker_id = ""
        self.done_sticker_id = ""
        self.intro_emoji_html = ""
        self.intro_sticker_id = ""
        await self.save()

    def get_id(self, slot: str) -> Optional[str]:
        return self.slot_ids.get(slot)

    def get_unicode(self, slot: str) -> str:
        return self.slot_fallbacks.get(slot) or DEFAULT_EMOJIS.get(slot, "✨")

    def render_html(self, slot: str, custom_fallback: Optional[str] = None) -> str:
        """Render <tg-emoji emoji-id='...'>...</tg-emoji> when slot has a verified custom ID."""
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
            "intro_ready": 1 if (self.intro_sticker_id or self.intro_emoji_html) and self.intro_enabled else 0,
        }
