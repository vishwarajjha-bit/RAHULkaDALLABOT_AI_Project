"""Reusable RGB-styled Bot API inline keyboards powered by real Premium Custom Emojis."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from services.bot_api import build_inline_button as btn
from services.emoji_pack import EmojiRegistry

ButtonRow = List[Dict[str, Any]]


def icon_btn(
    text: str,
    callback_data: str,
    slot: str,
    emojis: Optional[EmojiRegistry] = None,
    style: Optional[str] = None,
) -> Dict[str, Any]:
    """Build an inline button decorated with real icon_custom_emoji_id when available."""
    if emojis is not None:
        prefix, icon_id = emojis.render_button_props(slot)
        return btn(f"{prefix}{text}", callback_data, style=style, icon_custom_emoji_id=icon_id)
    return btn(text, callback_data, style=style)


def main_dashboard_kb(
    global_paused: bool,
    anim_on: bool,
    emojis: Optional[EmojiRegistry] = None,
) -> List[ButtonRow]:
    pause_btn = (
        icon_btn("Resume All AI", "dash:resume_all", "online", emojis, style="success")
        if global_paused
        else icon_btn("Pause All AI", "dash:pause_all", "pause", emojis, style="danger")
    )
    anim_label = "Intro Anim: ON" if anim_on else "Intro Anim: OFF"
    return [
        [
            icon_btn("Add Account", "acc:add", "add", emojis, style="success"),
            icon_btn("Accounts", "acc:list", "accounts", emojis, style="primary"),
        ],
        [
            icon_btn("Revive & Tag GC", "tag:start", "rocket", emojis, style="success"),
            icon_btn("Schedules", "tag:schedules", "schedule", emojis, style="primary"),
        ],
        [
            icon_btn("Global DM Reply", "set:global_dm", "dm", emojis, style="primary"),
            icon_btn(anim_label, "set:toggle_anim", "anim", emojis, style="primary"),
        ],
        [
            icon_btn("Emojis & Stickers", "emo:menu", "spark", emojis, style="success"),
            icon_btn("Backup & Logs", "set:backup_menu", "backup", emojis, style="primary"),
        ],
        [
            icon_btn("Sub-Admins", "adm:list", "crown", emojis, style="primary"),
            pause_btn,
        ],
        [
            icon_btn("Refresh Dashboard", "dash:home", "refresh", emojis, style="primary"),
        ],
    ]


def numpad_kb(prefix: str, cancel_cb: str = "dash:home") -> List[ButtonRow]:
    return [
        [btn("1", f"{prefix}:1"), btn("2", f"{prefix}:2"), btn("3", f"{prefix}:3")],
        [btn("4", f"{prefix}:4"), btn("5", f"{prefix}:5"), btn("6", f"{prefix}:6")],
        [btn("7", f"{prefix}:7"), btn("8", f"{prefix}:8"), btn("9", f"{prefix}:9")],
        [
            btn("❌ Clear", f"{prefix}:clear", style="danger"),
            btn("0", f"{prefix}:0"),
            btn("✅ Submit", f"{prefix}:submit", style="success"),
        ],
        [btn("🏠 Cancel", cancel_cb, style="danger")],
    ]


def back_home_kb(back_cb: str = "dash:home") -> List[ButtonRow]:
    return [[btn("🔙 Back", back_cb, style="primary"), btn("🏠 Dashboard", "dash:home", style="primary")]]


def format_numpad_display(value: str) -> str:
    return " ".join(value) if value else "- - - - -"
