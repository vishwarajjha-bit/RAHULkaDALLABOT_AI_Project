"""Reusable RGB-styled Bot API inline keyboards with luxury small-caps typography
and real Telegram Premium custom emoji icons.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from services.bot_api import build_inline_button as btn, to_small_caps
from services.emoji_pack import EmojiRegistry

ButtonRow = List[Dict[str, Any]]


def icon_btn(
    text: str,
    callback_data: str,
    slot: str,
    emojis: Optional[EmojiRegistry] = None,
    style: Optional[str] = None,
    premium_font: bool = True,
) -> Dict[str, Any]:
    """Build a premium inline button with small-caps font, RGB style & icon_custom_emoji_id."""
    display_text = to_small_caps(text) if premium_font else text
    if emojis is not None:
        prefix, icon_id = emojis.render_button_props(slot)
        fb = emojis.get_unicode(slot)
        return btn(
            f"{prefix}{display_text}",
            callback_data,
            style=style,
            icon_custom_emoji_id=icon_id,
            fallback_emoji=fb if icon_id else None,
        )
    return btn(display_text, callback_data, style=style)


def dashboard_button_groups(
    global_paused: bool,
    anim_on: bool,
    emojis: Optional[EmojiRegistry] = None,
) -> Tuple[List[ButtonRow], List[ButtonRow]]:
    """Split main dashboard buttons into two sleek embedded Rich Message groups:
    - action_rows: Core account & revival actions (embedded right below the live stats table)
    - control_rows: Customization, backups, admins & status controls (embedded below the note quote)
    """
    pause_btn = (
        icon_btn("Resume All AI", "dash:resume_all", "online", emojis, style="success")
        if global_paused
        else icon_btn("Pause All AI", "dash:pause_all", "pause", emojis, style="danger")
    )
    anim_label = "Intro Anim: ON" if anim_on else "Intro Anim: OFF"

    action_rows: List[ButtonRow] = [
        [
            icon_btn("Add Account", "acc:add", "add", emojis, style="success"),
            icon_btn("Accounts", "acc:list", "accounts", emojis, style="primary"),
        ],
        [
            icon_btn("Revive & Tag GC", "tag:start", "rocket", emojis, style="success"),
            icon_btn("Schedules", "tag:schedules", "schedule", emojis, style="primary"),
        ],
    ]
    control_rows: List[ButtonRow] = [
        [
            icon_btn("Trigger Words", "trg:menu", "target", emojis, style="success"),
            icon_btn("Global DM Reply", "set:global_dm", "dm", emojis, style="primary"),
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
            icon_btn(anim_label, "set:toggle_anim", "anim", emojis, style="primary"),
            icon_btn("Dashboard Video", "vid:menu", "media", emojis, style="primary"),
        ],
        [
            icon_btn("Refresh Dashboard", "dash:home", "refresh", emojis, style="primary"),
        ],
    ]
    return action_rows, control_rows


def main_dashboard_kb(
    global_paused: bool,
    anim_on: bool,
    emojis: Optional[EmojiRegistry] = None,
) -> List[ButtonRow]:
    action_rows, control_rows = dashboard_button_groups(global_paused, anim_on, emojis=emojis)
    return action_rows + control_rows


def numpad_kb(prefix: str, cancel_cb: str = "dash:home", emojis: Optional[EmojiRegistry] = None) -> List[ButtonRow]:
    return [
        [btn("1", f"{prefix}:1"), btn("2", f"{prefix}:2"), btn("3", f"{prefix}:3")],
        [btn("4", f"{prefix}:4"), btn("5", f"{prefix}:5"), btn("6", f"{prefix}:6")],
        [btn("7", f"{prefix}:7"), btn("8", f"{prefix}:8"), btn("9", f"{prefix}:9")],
        [
            icon_btn("Clear", f"{prefix}:clear", "cancel", emojis, style="danger"),
            btn("0", f"{prefix}:0"),
            icon_btn("Submit", f"{prefix}:submit", "check", emojis, style="success"),
        ],
        [icon_btn("Cancel", cancel_cb, "home", emojis, style="danger")],
    ]


def back_home_kb(back_cb: str = "dash:home", emojis: Optional[EmojiRegistry] = None) -> List[ButtonRow]:
    return [
        [
            icon_btn("Back", back_cb, "back", emojis, style="primary"),
            icon_btn("Dashboard", "dash:home", "home", emojis, style="primary"),
        ]
    ]


def format_numpad_display(value: str) -> str:
    return " ".join(value) if value else "- - - - -"
