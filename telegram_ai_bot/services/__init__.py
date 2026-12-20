"""External service adapters: APInex AI gateway, prompts, Bot API 10.1+ client, and backups."""

from .apinex_client import APInexClient, APInexError
from .backup_service import BackupService
from .bot_api import (
    BotAPI,
    auto_button_style,
    build_inline_button,
    build_rich_dashboard,
    rich_divider,
    rich_heading,
    rich_paragraph,
    rich_quote,
    rich_table,
)
from .emoji_pack import EmojiRegistry
from .prompts import build_chat_messages, build_tag_gen_messages, clean_short_reply

__all__ = [
    "APInexClient",
    "APInexError",
    "BackupService",
    "BotAPI",
    "EmojiRegistry",
    "auto_button_style",
    "build_inline_button",
    "build_rich_dashboard",
    "build_chat_messages",
    "build_tag_gen_messages",
    "clean_short_reply",
    "rich_divider",
    "rich_heading",
    "rich_paragraph",
    "rich_quote",
    "rich_table",
]
