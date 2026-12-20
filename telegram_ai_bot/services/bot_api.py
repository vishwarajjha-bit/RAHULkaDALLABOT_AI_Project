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
def rich_heading(text: str, level: int = 2) -> Dict[str, Any]:
    return {"type": "section_heading", "level": max(1, min(6, level)), "text": text}


def rich_paragraph(text: str) -> Dict[str, Any]:
    return {"type": "paragraph", "text": text}


def rich_quote(text: str) -> Dict[str, Any]:
    return {"type": "block_quotation", "text": text}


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


def rich_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    is_bordered: bool = True,
    is_striped: bool = True,
    is_compact: bool = True,
) -> Dict[str, Any]:
    """Build an InputRichBlockTable matching Telegram Bot API 10.1+ schema."""
    return {
        "type": "table",
        "is_bordered": is_bordered,
        "is_striped": is_striped,
        "is_compact": is_compact,
        "rows": [
            [{"text": str(h), "is_header": True} for h in headers]
        ] + [
            [{"text": str(cell), "is_header": False} for cell in row]
            for row in rows
        ],
    }


def _rich_button_to_html(btn_dict: Dict[str, Any]) -> str:
    """Render a button dict as a Telegram Bot API 10.1+ <tg-button> tag with custom emoji support."""
    label_raw = str(btn_dict.get("text", ""))
    icon_id = btn_dict.get("icon_custom_emoji_id")
    if icon_id:
        label_html = f'<tg-emoji emoji-id="{html.escape(str(icon_id))}">✨</tg-emoji> {html.escape(label_raw)}'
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
        elif btype == "table":
            t_rows: List[str] = []
            for row in blk.get("rows", []):
                cells_iter = row.get("cells", []) if isinstance(row, dict) else row
                rendered_cells = []
                for c in cells_iter:
                    tag = "th" if c.get("is_header") else "td"
                    rendered_cells.append(f"<{tag}>{html.escape(str(c.get('text', '')))}</{tag}>")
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


def build_rich_dashboard(
    title: str,
    subtitle: str,
    metrics: Sequence[Tuple[str, str]],
    note: str = "",
    title_html: str = "",
    subtitle_html: str = "",
    note_html: str = "",
    action_rows: Optional[Sequence[Sequence[Dict[str, Any]]]] = None,
    control_rows: Optional[Sequence[Sequence[Dict[str, Any]]]] = None,
) -> List[Dict[str, Any]]:
    """Build a premium Admin Dashboard using Bot API 10.1+ rich blocks and embedded buttons."""
    styled_title = to_sans_bold(title)
    h_blk = rich_heading(styled_title, level=1)
    h_blk["html_text"] = title_html or styled_title
    p_blk = rich_paragraph(subtitle)
    if subtitle_html:
        p_blk["html_text"] = subtitle_html

    blocks: List[Dict[str, Any]] = [
        h_blk,
        p_blk,
        rich_divider(),
        rich_table(
            headers=[to_small_caps("Metric"), to_small_caps("Status")],
            rows=[(to_small_caps(k), v) for k, v in metrics],
        ),
    ]
    if action_rows:
        blocks.extend(rich_buttons(action_rows, align="center"))
    if note:
        q_blk = rich_quote(note)
        if note_html:
            q_blk["html_text"] = note_html
        blocks.append(q_blk)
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
    def _strip_button_styles(reply_markup: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not reply_markup or "inline_keyboard" not in reply_markup:
            return reply_markup
        cleaned_rows = []
        for row in reply_markup["inline_keyboard"]:
            cleaned_rows.append(
                [{k: v for k, v in btn.items() if k not in {"style", "icon_custom_emoji_id"}} for btn in row]
            )
        return {**reply_markup, "inline_keyboard": cleaned_rows}

    async def call(self, method: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        client = await self._client()
        data = dict(payload or {})
        if self._style_supported is False and "reply_markup" in data:
            data["reply_markup"] = self._strip_button_styles(data.get("reply_markup"))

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
                # Ensure flat 1D row of RichMessageButton (no icon_custom_emoji_id allowed here)
                flat_source = raw_btns if (raw_btns and isinstance(raw_btns[0], dict)) else (
                    [b for r in raw_btns for b in r] if raw_btns else []
                )
                drop_keys = {"icon_custom_emoji_id", "style"} if strip_styles else {"icon_custom_emoji_id"}
                item["buttons"] = [
                    {k: v for k, v in b.items() if k not in drop_keys}
                    for b in flat_source[:8]
                ]
            cleaned.append(item)
        return cleaned

    async def send_rich_message(
        self,
        chat_id: int,
        blocks: Sequence[Dict[str, Any]],
        buttons: Optional[List[List[Dict[str, Any]]]] = None,
    ) -> Dict[str, Any]:
        """Send Bot API 10.1+ rich block message with embedded buttons and 4-tier fallback:
        1) sendRichMessage with rich_message.html (<table bordered striped> + <tg-button-row> + <tg-emoji>)
        2) sendRichMessage with structured blocks (1D InputRichBlockButtons per row)
        3) sendRichMessage with buttons moved to reply_markup inline_keyboard
        4) Standard HTML sendMessage with reply_markup inline_keyboard
        """
        plain_blocks, embedded_rows = self._strip_embedded_buttons(blocks)
        fallback_buttons = buttons if buttons is not None else (embedded_rows or None)

        if self._rich_supported is not False:
            # Tier 1: Rich HTML with native <tg-button-row> & <tg-emoji> INSIDE embedded buttons
            if embedded_rows:
                try:
                    rich_html = blocks_to_rich_html(blocks)
                    res = await self.call(
                        "sendRichMessage",
                        {"chat_id": chat_id, "rich_message": {"html": rich_html}},
                    )
                    self._rich_supported = True
                    return res
                except RuntimeError as exc:
                    err_low = str(exc).lower()
                    logger.warning("Rich HTML (<tg-button-row>) rejected: %s", exc)
                    if "method not found" in err_low or "404" in err_low:
                        self._rich_supported = False

            # Tier 2: Structured blocks with official flat 1D InputRichBlockButtons per row
            if self._rich_supported is not False and embedded_rows:
                try:
                    res = await self.call(
                        "sendRichMessage",
                        {
                            "chat_id": chat_id,
                            "rich_message": {"blocks": self._clean_rich_blocks(blocks, strip_styles=(self._style_supported is False))},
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
                    "rich_message": {"blocks": self._clean_rich_blocks(plain_blocks)},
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

        # Tier 4: Standard HTML message with RGB buttons & custom emoji icons
        return await self.send_message(chat_id, blocks_to_html(blocks), buttons=fallback_buttons, parse_mode="HTML")

    async def send_reveal_dashboard(
        self,
        chat_id: int,
        blocks: Sequence[Dict[str, Any]],
        buttons: List[List[Dict[str, Any]]],
        animate: bool = True,
    ) -> Dict[str, Any]:
        """Animate /start dashboard word-by-word from top to bottom, then lock in buttons."""
        fallback_html = blocks_to_html(blocks)
        if not animate:
            return await self.send_rich_message(chat_id, blocks, buttons=buttons)

        plain_text = "\n\n".join(
            str(b.get("text", ""))
            for b in blocks
            if b.get("type") in {"section_heading", "paragraph", "block_quotation"} and b.get("text")
        )
        frames = chunk_reveal_frames(plain_text, words_per_step=4)
        # Cap animation to ~6 smooth steps to avoid flooding & keep it snappy (~1.8s)
        if len(frames) > 6:
            step = len(frames) / 6
            frames = [frames[min(len(frames) - 1, int(i * step))] for i in range(6)]
            frames[-1] = plain_text

        # Path 1: Try native Bot API streaming draft (sendMessageDraft)
        if self._draft_supported is not False:
            draft_id = random.randint(1, 2_000_000_000)
            try:
                for frame in frames:
                    await self.call(
                        "sendMessageDraft",
                        {"chat_id": chat_id, "draft_id": draft_id, "text": frame + " ▌"},
                    )
                    await asyncio.sleep(0.28)
                self._draft_supported = True
                return await self.send_rich_message(chat_id, blocks, buttons=buttons)
            except RuntimeError as exc:
                if "method not found" in str(exc).lower() or "sendmessagedraft" in str(exc).lower():
                    self._draft_supported = False
                else:
                    logger.debug("sendMessageDraft fallback: %s", exc)

        # Path 2: Progressive editMessageText fallback (smooth chunk reveal)
        sent = await self.send_message(chat_id, html.escape(frames[0]) + " ▌", parse_mode="HTML")
        msg_id = int(sent["message_id"])
        for frame in frames[1:]:
            await asyncio.sleep(0.35)
            try:
                await self.edit_message(chat_id, msg_id, html.escape(frame) + " ▌", parse_mode="HTML")
            except Exception:
                break
        await asyncio.sleep(0.25)
        await self.edit_message(chat_id, msg_id, fallback_html, buttons=buttons, parse_mode="HTML")
        return sent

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
