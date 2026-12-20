"""Hybrid Telegram Bot API 10.1+ HTTP wrapper.

Supports:
- sendRichMessage with structured headings, paragraphs, tables, dividers, quotes,
  and embedded interactive button blocks (type: "buttons")
- Premium Unicode typography helpers (small caps, sans bold, sans bold italic)
- Native RGB button styles (primary / success / danger / link) + custom emoji icons
- Smooth /start streaming reveal via sendMessageDraft with editMessageText fallback
- Graceful automatic fallback: embedded buttons -> reply_markup -> standard HTML
"""

from __future__ import annotations

import asyncio
import html
import json
import logging
import random
from pathlib import Path
from typing import Any, Callable, Awaitable, Dict, List, Optional, Sequence, Tuple

try:
    import httpx
except ImportError:  # pragma: no cover - allows stdlib-only unit tests
    httpx = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


# --- RGB Button Style Helpers (upgraded from bot_dfa7b305.py to Bot API 9.4+/10.x) ---
def auto_button_style(text: str, callback_data: str = "") -> str:
    """Assign native Bot API button style ('danger' | 'success' | 'primary')."""
    t = (text or "").lower()
    d = (callback_data or "").lower()
    danger_keys = (
        "stop", "cancel", "delete", "remove", "logout", "disable", "pause", "reset",
        "ban", "clear", "off", "🛑", "❌", "🗑", "🚫", "⏸",
    )
    success_keys = (
        "start", "confirm", "save", "add", "login", "enable", "resume", "active",
        "submit", "restore", "send now", "revive", "on", "✅", "🟢", "➕", "🚀", "💾",
    )
    if any(k in t for k in danger_keys) or any(k in d for k in ("stop", "del", "logout", "cancel", "pause", "reset")):
        return "danger"
    if any(k in t for k in success_keys) or any(k in d for k in ("start", "confirm", "save", "add", "login", "resume")):
        return "success"
    return "primary"


def build_inline_button(
    text: str,
    callback_data: Optional[str] = None,
    url: Optional[str] = None,
    style: Optional[str] = None,
    icon_custom_emoji_id: Optional[str] = None,
    fallback_emoji: Optional[str] = None,
) -> Dict[str, Any]:
    """Construct a Bot API InlineKeyboardButton dict with optional native style."""
    btn: Dict[str, Any] = {"text": text}
    if url:
        btn["url"] = url
    elif callback_data is not None:
        btn["callback_data"] = callback_data
    chosen = style or auto_button_style(text, callback_data or "")
    if chosen in {"primary", "success", "danger", "link"}:
        btn["style"] = chosen
    if icon_custom_emoji_id:
        btn["icon_custom_emoji_id"] = icon_custom_emoji_id
    if fallback_emoji:
        btn["_fallback_emoji"] = fallback_emoji
    return btn


# --- Premium Unicode Typography Helpers (renders natively on Android/iOS/Desktop) ---
_SMALL_CAPS_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ",
)

_SANS_BOLD_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789",
    "𝗔𝗕𝗖𝗗𝗘𝗙𝗚𝗛𝗜𝗝𝗞𝗟𝗠𝗡𝗢𝗣𝗤𝗥𝗦𝗧𝗨𝗩𝗪𝗫𝗬𝗭𝗮𝗯𝗰𝗱𝗲𝗳𝗴𝗵𝗶𝗷𝗸𝗹𝗺𝗻𝗼𝗽𝗾𝗿𝘀𝘁𝘂𝘃𝘄𝘅𝘆𝘇𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵",
)

_SANS_BOLD_ITALIC_MAP = str.maketrans(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz",
    "𝘼𝘽𝘾𝘿𝙀𝙁𝙂𝙃𝙄𝙅𝙆𝙇𝙈𝙉𝙊𝙋𝙌𝙍𝙎𝙏𝙐𝙑𝙒𝙓𝙔𝙕𝙖𝙗𝙘𝙙𝙚𝙛𝙜𝙝𝙞𝙟𝙠𝙡𝙢𝙣𝙤𝙥𝙦𝙧𝙨𝙩𝙪𝙫𝙬𝙭𝙮𝙯",
)


def to_small_caps(text: str) -> str:
    """Convert ASCII letters to sleek Telegram-safe small caps, preserving emojis/symbols."""
    return (text or "").translate(_SMALL_CAPS_MAP)


def to_sans_bold(text: str) -> str:
    """Convert ASCII letters/digits to bold geometric sans-serif display font."""
    return (text or "").translate(_SANS_BOLD_MAP)


def to_sans_bold_italic(text: str) -> str:
    """Convert ASCII letters to sleek bold-italic accent font."""
    return (text or "").translate(_SANS_BOLD_ITALIC_MAP)


# --- Bot API 10.1+ Rich Message Block Builders ---
def rich_heading(text: str, level: int = 2, html_text: str = "") -> Dict[str, Any]:
    blk: Dict[str, Any] = {"type": "section_heading", "level": max(1, min(6, level)), "text": text}
    if html_text:
        blk["html_text"] = html_text
    return blk


def rich_paragraph(text: str, html_text: str = "") -> Dict[str, Any]:
    blk: Dict[str, Any] = {"type": "paragraph", "text": text}
    if html_text:
        blk["html_text"] = html_text
    return blk


def rich_quote(text: str, html_text: str = "") -> Dict[str, Any]:
    blk: Dict[str, Any] = {"type": "block_quotation", "text": text}
    if html_text:
        blk["html_text"] = html_text
    return blk


def rich_divider() -> Dict[str, Any]:
    return {"type": "divider"}


def rich_buttons(rows: Sequence[Sequence[Dict[str, Any]]], align: str = "center") -> List[Dict[str, Any]]:
    """Build official InputRichBlockButtons blocks: one block per row (1D array of 1–8 buttons).

    Per Telegram Bot API 10.1+, each `type: "buttons"` block represents ONE row.
    """
    out: List[Dict[str, Any]] = []
    for row in rows:
        flat_row = [dict(b) for b in row if b]
        if flat_row:
            out.append({"type": "buttons", "align": align, "buttons": flat_row[:8]})
    return out


def _make_table_cell(cell: Any, is_header: bool) -> Dict[str, Any]:
    """Create a rich table cell dict supporting plain text or (plain_text, html_text) tuples."""
    if isinstance(cell, (tuple, list)) and len(cell) == 2:
        plain_val, html_val = cell
        out: Dict[str, Any] = {"text": str(plain_val), "is_header": is_header}
        if html_val:
            out["html_text"] = str(html_val)
        return out
    return {"text": str(cell), "is_header": is_header}


def rich_table(
    headers: Sequence[Any],
    rows: Sequence[Sequence[Any]],
    is_bordered: bool = True,
    is_striped: bool = True,
    is_compact: bool = True,
) -> Dict[str, Any]:
    """Build an InputRichBlockTable matching Telegram Bot API 10.1+ schema.

    Cells may be plain strings or `(plain_text, html_text)` tuples so `<tg-emoji>`
    renders natively inside Rich HTML `<table>` cells while keeping JSON blocks clean.
    """
    return {
        "type": "table",
        "is_bordered": is_bordered,
        "is_striped": is_striped,
        "is_compact": is_compact,
        "rows": [
            [_make_table_cell(h, True) for h in headers]
        ] + [
            [_make_table_cell(cell, False) for cell in row]
            for row in rows
        ],
    }


def rich_video(
    file_id: str,
    media_id: str = "dash_hero_video",
    kind: str = "video",
) -> Dict[str, Any]:
    """Build a Rich Message video/animation block referencing InputRichMessageMedia."""
    return {
        "type": "video",
        "id": media_id,
        "file_id": file_id,
        "kind": "animation" if kind == "animation" else "video",
    }


def extract_rich_media(blocks: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Extract Bot API 10.2 InputRichMessageMedia entries for all video/animation blocks."""
    media_items: List[Dict[str, Any]] = []
    for blk in blocks:
        if blk.get("type") == "video" and blk.get("file_id") and blk.get("id"):
            kind = "animation" if blk.get("kind") == "animation" else "video"
            inner: Dict[str, Any] = {"type": kind, "media": str(blk["file_id"])}
            if kind == "video":
                inner["supports_streaming"] = True
            media_items.append({"id": str(blk["id"]), "media": inner})
    return media_items


def _rich_button_to_html(btn_dict: Dict[str, Any]) -> str:
    """Render a button dict as a Telegram Bot API 10.1+ <tg-button> tag with custom emoji support."""
    label_raw = str(btn_dict.get("text", ""))
    icon_id = btn_dict.get("icon_custom_emoji_id")
    fallback_emoji = str(btn_dict.get("_fallback_emoji") or "✨")
    if icon_id:
        label_html = (
            f'<tg-emoji emoji-id="{html.escape(str(icon_id))}">'
            f'{html.escape(fallback_emoji)}</tg-emoji> {html.escape(label_raw)}'
        )
    else:
        label_html = html.escape(label_raw)

    style = str(btn_dict.get("style") or "")
    style_attr = f' style="{html.escape(style)}"' if style in {"primary", "success", "danger", "link"} else ""
    if btn_dict.get("url"):
        return f'<tg-button type="url"{style_attr} url="{html.escape(str(btn_dict["url"]))}">{label_html}</tg-button>'
    cb_data = html.escape(str(btn_dict.get("callback_data", "")))
    return f'<tg-button type="callback_data"{style_attr} data="{cb_data}">{label_html}</tg-button>'


def blocks_to_rich_html(blocks: Sequence[Dict[str, Any]]) -> str:
    """Render blocks into Telegram Bot API 10.1+ Rich HTML with native tables & embedded <tg-button-row>."""
    def _render_text_or_html(blk: Dict[str, Any]) -> str:
        if blk.get("html_text"):
            return str(blk["html_text"])
        return html.escape(str(blk.get("text", "")))

    parts: List[str] = []
    for blk in blocks:
        btype = blk.get("type", "")
        if btype == "section_heading":
            lvl = max(1, min(6, int(blk.get("level", 2))))
            parts.append(f"<h{lvl}>{_render_text_or_html(blk)}</h{lvl}>")
        elif btype == "paragraph":
            parts.append(f"<p>{_render_text_or_html(blk)}</p>")
        elif btype == "block_quotation":
            parts.append(f"<blockquote>{_render_text_or_html(blk)}</blockquote>")
        elif btype == "divider":
            parts.append("<hr>")
        elif btype == "video" and blk.get("id"):
            scheme = "animation" if blk.get("kind") == "animation" else "video"
            mid = html.escape(str(blk["id"]))
            parts.append(f'<video src="tg://{scheme}?id={mid}"></video>')
        elif btype == "table":
            t_rows: List[str] = []
            for row in blk.get("rows", []):
                cells_iter = row.get("cells", []) if isinstance(row, dict) else row
                rendered_cells = []
                for c in cells_iter:
                    tag = "th" if c.get("is_header") else "td"
                    # Preserve trusted <tg-emoji> / inline HTML inside Rich table cells
                    cell_html = str(c["html_text"]) if c.get("html_text") else html.escape(str(c.get("text", "")))
                    rendered_cells.append(f"<{tag}>{cell_html}</{tag}>")
                t_rows.append(f"<tr>{''.join(rendered_cells)}</tr>")
            if t_rows:
                attrs = []
                if blk.get("is_bordered", True):
                    attrs.append("bordered")
                if blk.get("is_striped", True):
                    attrs.append("striped")
                attr_str = f" {' '.join(attrs)}" if attrs else ""
                parts.append(f"<table{attr_str}>{''.join(t_rows)}</table>")
        elif btype == "buttons":
            align = str(blk.get("align") or "center")
            btns = blk.get("buttons") or []
            # Support both 1D flat row (official) and legacy 2D rows defensively
            row_list = btns if (btns and isinstance(btns[0], dict)) else (btns[0] if btns else [])
            if btns and not isinstance(btns[0], dict):
                for r in btns:
                    if r:
                        inner = "".join(_rich_button_to_html(b) for b in r)
                        parts.append(f'<tg-button-row align="{html.escape(align)}">{inner}</tg-button-row>')
            elif row_list:
                inner = "".join(_rich_button_to_html(b) for b in row_list)
                parts.append(f'<tg-button-row align="{html.escape(align)}">{inner}</tg-button-row>')
    return "\n".join(p for p in parts if p)


def blocks_to_html(blocks: Sequence[Dict[str, Any]]) -> str:
    """Clean HTML fallback renderer preserving <tg-emoji> tags and skipping embedded button blocks."""
    def _render_text_or_html(blk: Dict[str, Any]) -> str:
        if blk.get("html_text"):
            return str(blk["html_text"])
        return html.escape(str(blk.get("text", "")))

    parts: List[str] = []
    for blk in blocks:
        btype = blk.get("type", "")
        if btype == "buttons":
            # Rendered via reply_markup inline_keyboard during fallback to avoid duplicates.
            continue
        if btype == "section_heading":
            parts.append(f"<b>{_render_text_or_html(blk)}</b>")
        elif btype == "paragraph":
            parts.append(_render_text_or_html(blk))
        elif btype == "block_quotation":
            parts.append(f"<blockquote>{_render_text_or_html(blk)}</blockquote>")
        elif btype == "divider":
            parts.append("━━━━━━━━━━━━━━━━━━")
        elif btype == "table":
            table_lines: List[str] = []
            for row in blk.get("rows", []):
                cells_iter = row.get("cells", []) if isinstance(row, dict) else row
                cells = [str(c.get("text", "")) for c in cells_iter]
                table_lines.append(" │ ".join(cells))
            if table_lines:
                parts.append(f"<pre>{html.escape(chr(10).join(table_lines))}</pre>")
    return "\n\n".join(p for p in parts if p)


def build_rich_panel(
    title: str,
    body: str = "",
    rows: Optional[Sequence[Sequence[Dict[str, Any]]]] = None,
    title_html: str = "",
    body_html: str = "",
    quote: str = "",
    quote_html: str = "",
    table: Optional[Dict[str, Any]] = None,
    extra_blocks: Optional[Sequence[Dict[str, Any]]] = None,
    heading_level: int = 2,
    align: str = "center",
) -> List[Dict[str, Any]]:
    """Build a uniform premium Rich Message screen with embedded <tg-button-row> buttons."""
    styled_title = to_sans_bold(title) if title else ""
    blocks: List[Dict[str, Any]] = []
    if styled_title or title_html:
        blocks.append(rich_heading(styled_title or title, level=heading_level, html_text=title_html or styled_title))
    if body or body_html:
        blocks.append(rich_paragraph(body, html_text=body_html))
    if table is not None:
        blocks.append(rich_divider())
        blocks.append(table)
    if quote or quote_html:
        blocks.append(rich_quote(quote, html_text=quote_html))
    if extra_blocks:
        blocks.extend(extra_blocks)
    if rows:
        blocks.append(rich_divider())
        blocks.extend(rich_buttons(rows, align=align))
    return blocks


def build_rich_dashboard(
    title: str,
    subtitle: str,
    metrics: Sequence[Tuple[Any, Any]],
    note: str = "",
    title_html: str = "",
    subtitle_html: str = "",
    note_html: str = "",
    action_rows: Optional[Sequence[Sequence[Dict[str, Any]]]] = None,
    control_rows: Optional[Sequence[Sequence[Dict[str, Any]]]] = None,
    metrics_html: Optional[Sequence[Tuple[str, str]]] = None,
    hero_video_file_id: str = "",
    hero_video_kind: str = "video",
) -> List[Dict[str, Any]]:
    """Build a premium Admin Dashboard using Bot API 10.1+/10.2 rich blocks, optional hero video right below headline, and embedded buttons."""
    styled_title = to_sans_bold(title)
    h_blk = rich_heading(styled_title, level=1, html_text=title_html or styled_title)
    p_blk = rich_paragraph(subtitle, html_text=subtitle_html)

    table_rows: List[Tuple[Any, Any]] = []
    for idx, (k, v) in enumerate(metrics):
        k_plain = to_small_caps(k) if isinstance(k, str) else k
        v_plain = v
        if metrics_html and idx < len(metrics_html):
            hk, hv = metrics_html[idx]
            table_rows.append(((k_plain, hk), (v_plain, hv)))
        else:
            table_rows.append((k_plain, v_plain))

    blocks: List[Dict[str, Any]] = [h_blk]
    if hero_video_file_id:
        blocks.append(rich_video(hero_video_file_id, media_id="dash_hero_video", kind=hero_video_kind))
    blocks.extend([
        p_blk,
        rich_divider(),
        rich_table(
            headers=[to_small_caps("Metric"), to_small_caps("Status")],
            rows=table_rows,
        ),
    ])
    if action_rows:
        blocks.extend(rich_buttons(action_rows, align="center"))
    if note:
        blocks.append(rich_quote(note, html_text=note_html))
    if control_rows:
        blocks.append(rich_divider())
        blocks.extend(rich_buttons(control_rows, align="center"))
    return blocks


def chunk_reveal_frames(text: str, words_per_step: int = 3) -> List[str]:
    """Split intro text into smooth progressive word chunks for /start reveal animation."""
    lines = text.splitlines()
    frames: List[str] = []
    accumulated: List[str] = []
    for line in lines:
        if not line.strip():
            accumulated.append("")
            continue
        words = line.split(" ")
        current_line_words: List[str] = []
        for idx in range(0, len(words), max(1, words_per_step)):
            current_line_words.extend(words[idx : idx + words_per_step])
            snapshot = "\n".join(accumulated + [" ".join(current_line_words)])
            frames.append(snapshot)
        accumulated.append(line)
    if frames and frames[-1] != text:
        frames.append(text)
    return frames or [text]


def build_welcome_animation_frames(
    text: str,
    chars_per_step: int = 1,
    max_reveal_steps: Optional[int] = None,
) -> Tuple[List[str], List[str]]:
    """Return (reveal_frames, erase_frames) for a fast letter-by-letter /start welcome animation."""
    full = (text or "").strip()
    if not full:
        return [], []
    step_size = max(1, chars_per_step)
    raw: List[str] = []
    idx = min(step_size, len(full))
    while idx < len(full):
        chunk = full[:idx].rstrip()
        if chunk and (not raw or chunk != raw[-1]):
            raw.append(chunk)
        idx += step_size
    if not raw or raw[-1] != full:
        raw.append(full)

    if max_reveal_steps and len(raw) > max_reveal_steps:
        step = (len(raw) - 1) / max(1, max_reveal_steps - 1)
        reveal = []
        for i in range(max_reveal_steps):
            candidate = raw[min(len(raw) - 1, int(round(i * step)))]
            if not reveal or candidate != reveal[-1]:
                reveal.append(candidate)
        reveal[-1] = full
    else:
        reveal = raw

    erase = list(reversed(reveal[:-1])) if len(reveal) > 1 else []
    return reveal, erase


class BotAPI:
    """Async Telegram Bot API client supporting Rich Messaging and Draft Streaming."""

    def __init__(self, token: str, timeout: float = 35.0) -> None:
        self.token = token
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.file_base_url = f"https://api.telegram.org/file/bot{token}"
        self._http: Optional[httpx.AsyncClient] = None
        self.timeout = timeout
        self._rich_supported: Optional[bool] = None
        self._draft_supported: Optional[bool] = None
        self._style_supported: Optional[bool] = None
        self._offset = 0
        self._stopping = False

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=self.timeout)
        return self._http

    async def close(self) -> None:
        self._stopping = True
        if self._http is not None and not self._http.is_closed:
            await self._http.aclose()
            self._http = None

    @staticmethod
    def _strip_internal_button_fields(reply_markup: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not reply_markup or "inline_keyboard" not in reply_markup:
            return reply_markup
        cleaned_rows = []
        for row in reply_markup["inline_keyboard"]:
            cleaned_rows.append(
                [{k: v for k, v in btn.items() if k != "_fallback_emoji"} for btn in row]
            )
        return {**reply_markup, "inline_keyboard": cleaned_rows}

    @staticmethod
    def _strip_button_styles(reply_markup: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not reply_markup or "inline_keyboard" not in reply_markup:
            return reply_markup
        cleaned_rows = []
        for row in reply_markup["inline_keyboard"]:
            cleaned_rows.append(
                [{k: v for k, v in btn.items() if k not in {"style", "icon_custom_emoji_id", "_fallback_emoji"}} for btn in row]
            )
        return {**reply_markup, "inline_keyboard": cleaned_rows}

    async def call(self, method: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        client = await self._client()
        data = dict(payload or {})
        if "reply_markup" in data:
            if self._style_supported is False:
                data["reply_markup"] = self._strip_button_styles(data.get("reply_markup"))
            else:
                data["reply_markup"] = self._strip_internal_button_fields(data.get("reply_markup"))

        resp = await client.post(f"{self.base_url}/{method}", json=data)
        body = resp.json()
        if not body.get("ok"):
            desc = str(body.get("description", "Unknown Bot API error"))
            # Graceful auto-fallback if button style or custom emoji icon isn't accepted by API layer
            if (
                ("style" in desc.lower() or "emoji" in desc.lower() or "icon" in desc.lower())
                and "reply_markup" in data
                and self._style_supported is not False
            ):
                self._style_supported = False
                data["reply_markup"] = self._strip_button_styles(data.get("reply_markup"))
                resp2 = await client.post(f"{self.base_url}/{method}", json=data)
                body = resp2.json()
                if body.get("ok"):
                    return body.get("result", {})
            raise RuntimeError(f"Bot API {method} failed: {desc}")
        if self._style_supported is None and "reply_markup" in data:
            self._style_supported = True
        return body.get("result", {})

    async def send_message(
        self,
        chat_id: int,
        text: str,
        buttons: Optional[List[List[Dict[str, Any]]]] = None,
        parse_mode: str = "HTML",
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }
        if buttons is not None:
            payload["reply_markup"] = {"inline_keyboard": buttons}
        return await self.call("sendMessage", payload)

    async def edit_message(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        buttons: Optional[List[List[Dict[str, Any]]]] = None,
        parse_mode: str = "HTML",
    ) -> Optional[Dict[str, Any]]:
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }
        if buttons is not None:
            payload["reply_markup"] = {"inline_keyboard": buttons}
        try:
            return await self.call("editMessageText", payload)
        except RuntimeError as exc:
            if "message is not modified" in str(exc).lower():
                return None
            raise

    async def delete_message(self, chat_id: int, message_id: int) -> None:
        try:
            await self.call("deleteMessage", {"chat_id": chat_id, "message_id": message_id})
        except Exception:
            pass

    async def answer_callback(self, callback_id: str, text: str = "", show_alert: bool = False) -> None:
        try:
            await self.call(
                "answerCallbackQuery",
                {"callback_query_id": callback_id, "text": text[:200], "show_alert": show_alert},
            )
        except Exception:
            pass

    @staticmethod
    def _strip_embedded_buttons(blocks: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[List[Dict[str, Any]]]]:
        """Separate non-button rich blocks from embedded button rows for fallback compatibility."""
        clean_blocks: List[Dict[str, Any]] = []
        extracted_rows: List[List[Dict[str, Any]]] = []
        for blk in blocks:
            if blk.get("type") == "buttons":
                raw_btns = blk.get("buttons") or []
                if raw_btns and isinstance(raw_btns[0], dict):
                    extracted_rows.append([dict(b) for b in raw_btns])
                else:
                    extracted_rows.extend([list(r) for r in raw_btns if r])
            else:
                clean_blocks.append(blk)
        return clean_blocks, extracted_rows

    @staticmethod
    def _clean_rich_blocks(blocks: Sequence[Dict[str, Any]], strip_styles: bool = False) -> List[Dict[str, Any]]:
        """Normalize blocks to strict Telegram Bot API 10.1+ InputRichBlock JSON schema."""
        cleaned: List[Dict[str, Any]] = []
        for blk in blocks:
            item = {k: v for k, v in blk.items() if k != "html_text"}
            if item.get("type") == "buttons":
                raw_btns = item.get("buttons") or []
                # Ensure flat 1D row of RichMessageButton (no icon_custom_emoji_id / _fallback_emoji allowed here)
                flat_source = raw_btns if (raw_btns and isinstance(raw_btns[0], dict)) else (
                    [b for r in raw_btns for b in r] if raw_btns else []
                )
                drop_keys = {"icon_custom_emoji_id", "_fallback_emoji", "style"} if strip_styles else {"icon_custom_emoji_id", "_fallback_emoji"}
                item["buttons"] = [
                    {k: v for k, v in b.items() if k not in drop_keys}
                    for b in flat_source[:8]
                ]
            elif item.get("type") == "video":
                kind = "animation" if item.get("kind") == "animation" else "video"
                vid_blk: Dict[str, Any] = {
                    "type": kind,
                    kind: str(item.get("file_id", "")),
                }
                if kind == "video":
                    vid_blk["supports_streaming"] = True
                item = vid_blk
            elif item.get("type") == "table":
                clean_rows = []
                for row in item.get("rows", []):
                    cells_iter = row.get("cells", []) if isinstance(row, dict) else row
                    clean_cells = [{k: v for k, v in c.items() if k != "html_text"} for c in cells_iter]
                    clean_rows.append(clean_cells)
                item["rows"] = clean_rows
            cleaned.append(item)
        return cleaned

    async def send_rich_message(
        self,
        chat_id: int,
        blocks: Sequence[Dict[str, Any]],
        buttons: Optional[List[List[Dict[str, Any]]]] = None,
    ) -> Dict[str, Any]:
        """Send Bot API 10.1+/10.2 rich block message with optional embedded video & buttons."""
        plain_blocks, embedded_rows = self._strip_embedded_buttons(blocks)
        fallback_buttons = buttons if buttons is not None else (embedded_rows or None)
        media_items = extract_rich_media(blocks)
        first_video = next((b for b in blocks if b.get("type") == "video" and b.get("file_id")), None)
        blocks_no_video = [b for b in blocks if b.get("type") != "video"]
        plain_no_video = [b for b in plain_blocks if b.get("type") != "video"]

        if self._rich_supported is not False:
            # Tier 1: Rich HTML with native <video src="tg://..."> + media array + <tg-button-row> + <tg-emoji>
            try:
                rich_payload: Dict[str, Any] = {"html": blocks_to_rich_html(blocks)}
                if media_items:
                    rich_payload["media"] = media_items
                res = await self.call(
                    "sendRichMessage",
                    {"chat_id": chat_id, "rich_message": rich_payload},
                )
                self._rich_supported = True
                return res
            except RuntimeError as exc:
                err_low = str(exc).lower()
                logger.warning("Rich HTML (<tg-button-row>/video) rejected: %s", exc)
                if "method not found" in err_low or "404" in err_low:
                    self._rich_supported = False

            # Tier 1b: If video was rejected inside Rich HTML, try Rich HTML without video block
            if self._rich_supported is not False and media_items:
                try:
                    # Send video above if API didn't accept inline <video> tag
                    if first_video:
                        await self.send_media(
                            chat_id,
                            str(first_video["file_id"]),
                            kind=str(first_video.get("kind", "video")),
                        )
                    res = await self.call(
                        "sendRichMessage",
                        {"chat_id": chat_id, "rich_message": {"html": blocks_to_rich_html(blocks_no_video)}},
                    )
                    self._rich_supported = True
                    return res
                except RuntimeError as exc:
                    logger.warning("Rich HTML (no-video) rejected: %s", exc)

            # Tier 2: Structured blocks with official flat 1D InputRichBlockButtons per row
            if self._rich_supported is not False and embedded_rows:
                try:
                    res = await self.call(
                        "sendRichMessage",
                        {
                            "chat_id": chat_id,
                            "rich_message": {"blocks": self._clean_rich_blocks(blocks_no_video, strip_styles=(self._style_supported is False))},
                        },
                    )
                    self._rich_supported = True
                    return res
                except RuntimeError as exc:
                    err_low = str(exc).lower()
                    logger.warning("Rich blocks (InputRichBlockButtons) rejected: %s", exc)
                    if "method not found" in err_low or "404" in err_low:
                        self._rich_supported = False

            # Tier 3: Rich blocks with traditional reply_markup inline_keyboard
            if self._rich_supported is not False:
                payload: Dict[str, Any] = {
                    "chat_id": chat_id,
                    "rich_message": {"blocks": self._clean_rich_blocks(plain_no_video)},
                }
                if fallback_buttons is not None:
                    payload["reply_markup"] = {"inline_keyboard": fallback_buttons}
                try:
                    res = await self.call("sendRichMessage", payload)
                    self._rich_supported = True
                    return res
                except RuntimeError as exc:
                    err_low = str(exc).lower()
                    logger.warning("sendRichMessage (reply_markup) rejected: %s", exc)
                    if "method not found" in err_low or "404" in err_low:
                        self._rich_supported = False

        # Tier 4: Standard sendVideo/sendAnimation caption fallback (keeps hero video visible!)
        fallback_html = blocks_to_html(blocks_no_video)
        if first_video and len(fallback_html) <= 1024:
            sent_vid = await self.send_media(
                chat_id,
                str(first_video["file_id"]),
                kind=str(first_video.get("kind", "video")),
                caption=fallback_html,
                buttons=fallback_buttons,
            )
            if sent_vid:
                return sent_vid
        elif first_video:
            await self.send_media(chat_id, str(first_video["file_id"]), kind=str(first_video.get("kind", "video")))
        return await self.send_message(chat_id, fallback_html, buttons=fallback_buttons, parse_mode="HTML")

    async def send_media(
        self,
        chat_id: int,
        file_id: str,
        kind: str = "video",
        caption: str = "",
        buttons: Optional[List[List[Dict[str, Any]]]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Send a Telegram video or animation/GIF safely by file_id."""
        if not file_id:
            return None
        is_anim = kind == "animation"
        method = "sendAnimation" if is_anim else "sendVideo"
        key = "animation" if is_anim else "video"
        payload: Dict[str, Any] = {"chat_id": chat_id, key: file_id}
        if not is_anim:
            payload["supports_streaming"] = True
        if caption:
            payload["caption"] = caption[:1024]
            payload["parse_mode"] = "HTML"
        if buttons is not None:
            payload["reply_markup"] = {"inline_keyboard": buttons}
        try:
            return await self.call(method, payload)
        except Exception as exc:
            logger.warning("%s failed: %s", method, exc)
            return None

    async def send_rich_panel(
        self,
        chat_id: int,
        title: str,
        body: str = "",
        rows: Optional[Sequence[Sequence[Dict[str, Any]]]] = None,
        replace_msg_id: Optional[int] = None,
        try_edit: bool = False,
        title_html: str = "",
        body_html: str = "",
        quote: str = "",
        quote_html: str = "",
        table: Optional[Dict[str, Any]] = None,
        extra_blocks: Optional[Sequence[Dict[str, Any]]] = None,
        heading_level: int = 2,
        align: str = "center",
    ) -> Dict[str, Any]:
        """Render any screen as a full Rich Message with embedded <tg-button-row> buttons.

        - When try_edit=True (e.g. rapid numpads / live progress), attempts in-place
          editMessageText with rich_message.html first so taps stay flicker-free.
        - Otherwise deletes replace_msg_id (if set) and sends a fresh sendRichMessage
          so menus cleanly transition with embedded buttons inside the message card.
        """
        blocks = build_rich_panel(
            title=title,
            body=body,
            rows=rows,
            title_html=title_html,
            body_html=body_html,
            quote=quote,
            quote_html=quote_html,
            table=table,
            extra_blocks=extra_blocks,
            heading_level=heading_level,
            align=align,
        )
        if replace_msg_id and try_edit and self._rich_supported is not False:
            try:
                rich_html = blocks_to_rich_html(blocks)
                res = await self.call(
                    "editMessageText",
                    {
                        "chat_id": chat_id,
                        "message_id": replace_msg_id,
                        "rich_message": {"html": rich_html},
                    },
                )
                return res or {"message_id": replace_msg_id}
            except RuntimeError as exc:
                err_low = str(exc).lower()
                if "message is not modified" in err_low:
                    return {"message_id": replace_msg_id}
                logger.debug("editMessageText rich_message fallback: %s", exc)

        if replace_msg_id:
            await self.delete_message(chat_id, replace_msg_id)
        return await self.send_rich_message(chat_id, blocks)

    async def _play_welcome_animation(self, chat_id: int, welcome_text: str) -> None:
        """Animate a bold welcome banner typing & erasing letter-by-letter at fast speed."""
        reveal, erase = build_welcome_animation_frames(welcome_text, chars_per_step=1, max_reveal_steps=None)
        if not reveal:
            return
        sent = await self.send_message(chat_id, f"<b>{html.escape(reveal[0])}▌</b>", parse_mode="HTML")
        msg_id = int(sent["message_id"])
        try:
            for frame in reveal[1:]:
                await asyncio.sleep(0.14)
                await self.edit_message(chat_id, msg_id, f"<b>{html.escape(frame)}▌</b>", parse_mode="HTML")
            # Brief hold on full bold welcome banner (no cursor)
            await self.edit_message(chat_id, msg_id, f"<b>{html.escape(reveal[-1])}</b>", parse_mode="HTML")
            await asyncio.sleep(0.45)
            # Fast letter-by-letter reverse erase animation
            for frame in erase:
                await self.edit_message(chat_id, msg_id, f"<b>{html.escape(frame)}▌</b>", parse_mode="HTML")
                await asyncio.sleep(0.02)
        except Exception as exc:
            logger.debug("Welcome animation ended early: %s", exc)
        finally:
            await self.delete_message(chat_id, msg_id)

    async def send_reveal_dashboard(
        self,
        chat_id: int,
        blocks: Sequence[Dict[str, Any]],
        buttons: List[List[Dict[str, Any]]],
        animate: bool = True,
        welcome_text: str = "",
    ) -> Dict[str, Any]:
        """Play bold welcome typing -> erase animation on /start, then show the full
        Rich Message dashboard directly with ALL Premium custom emojis & embedded buttons.
        """
        if animate and welcome_text:
            await self._play_welcome_animation(chat_id, welcome_text)
        return await self.send_rich_message(chat_id, blocks, buttons=buttons)

    async def send_sticker(self, chat_id: int, sticker_file_id: str) -> Optional[Dict[str, Any]]:
        """Send a Telegram premium/animated/static sticker safely."""
        if not sticker_file_id:
            return None
        try:
            return await self.call("sendSticker", {"chat_id": chat_id, "sticker": sticker_file_id})
        except Exception as exc:
            logger.debug("sendSticker skipped: %s", exc)
            return None

    async def get_sticker_set(self, short_name: str) -> Dict[str, Any]:
        """Fetch real Telegram emoji/sticker set metadata including custom_emoji_ids."""
        return await self.call("getStickerSet", {"name": short_name})

    async def send_document(self, chat_id: int, file_path: str, caption: str = "") -> Dict[str, Any]:
        client = await self._client()
        path = Path(file_path)
        with path.open("rb") as fh:
            files = {"document": (path.name, fh.read())}
        data = {"chat_id": str(chat_id), "caption": caption[:1000], "parse_mode": "HTML"}
        resp = await client.post(f"{self.base_url}/sendDocument", data=data, files=files)
        body = resp.json()
        if not body.get("ok"):
            raise RuntimeError(f"sendDocument failed: {body.get('description')}")
        return body.get("result", {})

    async def download_file(self, file_id: str, dest_path: str) -> str:
        info = await self.call("getFile", {"file_id": file_id})
        rel = info["file_path"]
        client = await self._client()
        resp = await client.get(f"{self.file_base_url}/{rel}")
        resp.raise_for_status()
        Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
        Path(dest_path).write_bytes(resp.content)
        return dest_path

    async def run_polling(
        self,
        on_update: Callable[[Dict[str, Any]], Awaitable[None]],
    ) -> None:
        self._stopping = False
        while not self._stopping:
            try:
                updates = await self.call(
                    "getUpdates",
                    {
                        "offset": self._offset,
                        "timeout": 25,
                        "allowed_updates": ["message", "callback_query"],
                    },
                )
                for upd in updates:
                    self._offset = max(self._offset, int(upd["update_id"]) + 1)
                    try:
                        await on_update(upd)
                    except Exception as exc:
                        logger.exception("Update handler error: %s", exc)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("Polling error: %s — retrying in 3s", exc)
                await asyncio.sleep(3.0)
