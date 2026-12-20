"""Main Bot API update router: /start streaming dashboard, settings, backup/restore, sub-admins."""

from __future__ import annotations

import asyncio
import html
import json
import tempfile
from pathlib import Path
from typing import Any, Dict, List

from config.constants import ADMIN_PERMISSIONS
from services.bot_api import (
    build_rich_dashboard,
    rich_table,
    to_sans_bold,
    to_sans_bold_italic,
    to_small_caps,
)
from services.emoji_pack import (
    SLOT_LABELS,
    extract_custom_emojis_from_message,
    extract_pack_short_name,
)
from .accounts_ui import AccountsUI
from .context import AppContext
from .keyboards import back_home_kb, dashboard_button_groups, icon_btn
from .tagger_ui import TaggerUI


class Router:
    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx
        self.accounts_ui = AccountsUI(ctx)
        self.tagger_ui = TaggerUI(ctx)

    async def handle_update(self, update: Dict[str, Any]) -> None:
        if "callback_query" in update:
            await self._handle_callback(update["callback_query"])
        elif "message" in update:
            await self._handle_message(update["message"])

    async def _build_dashboard(self) -> tuple[List[Dict[str, Any]], List[List[Dict[str, Any]]]]:
        accounts = await self.ctx.db.list_accounts()
        online_count = sum(1 for a in accounts if a.get("status") == "online")
        groups = await self.ctx.db.list_group_configs()
        active_groups = sum(1 for g in groups if g.get("enabled"))
        schedules = await self.ctx.db.list_pending_schedules()
        trigger_words = await self.ctx.db.list_trigger_words()
        anim_on = await self.ctx.get_bool_setting("start_animation", self.ctx.settings.default_start_animation)

        e = self.ctx.emojis
        emo_stats = e.summary()
        title_core = "AI Group Controller"
        title_plain = f"{e.get_unicode('brand')} {title_core} {e.get_unicode('spark')}"
        title_html = f"{e.render_html('brand')} {to_sans_bold(title_core)} {e.render_html('spark')}"
        sub_text = "Multi-account Hinglish persona manager with APInex AI & Group Revival Tagger."
        sub_plain = f"{e.get_unicode('bolt')} {to_sans_bold_italic('Control Center')} — {sub_text}"
        sub_html = f"{e.render_html('bolt')} <i>{to_sans_bold_italic('Control Center')} — Multi-account Hinglish persona manager with APInex AI &amp; Group Revival Tagger.</i>"
        note_text = "Har managed account ke bio me 'AI controlled account' rakhein. Secrets sirf .env me safe hain."
        note_plain = f"{e.get_unicode('admin')} {note_text}"
        note_html = f"{e.render_html('admin')} {note_text}"

        paused = self.ctx.accounts.global_paused
        status_slot = "pause" if paused else "online"
        status_label = "Paused" if paused else "Active"
        status_val_html = f"{e.render_html(status_slot)} <b>{html.escape(status_label)}</b>"

        raw_metrics = [
            ("accounts", "Accounts Online", f"{online_count} / {len(accounts)}", f"<b>{online_count} / {len(accounts)}</b>"),
            ("chat", "Active AI Groups", f"{active_groups}", f"<b>{active_groups}</b>"),
            ("target", "Trigger Words", f"{len(trigger_words)}", f"<b>{len(trigger_words)}</b>"),
            ("schedule", "Pending Schedules", f"{len(schedules)}", f"<b>{len(schedules)}</b>"),
            ("spark", "Premium Emojis", f"{emo_stats['pool_size']} ({emo_stats['bound_slots']}/{emo_stats['total_slots']})", f"<b>{emo_stats['pool_size']}</b> ({emo_stats['bound_slots']}/{emo_stats['total_slots']})"),
            ("fire", "APInex Model", self.ctx.settings.apinex_model, f"<code>{html.escape(self.ctx.settings.apinex_model)}</code>"),
            (status_slot, "Status", status_label, status_val_html),
        ]
        metrics = [(f"{e.get_unicode(slot)} {label}", val) for slot, label, val, _vh in raw_metrics]
        metrics_html = [
            (f"{e.render_html(slot)} {html.escape(to_small_caps(label))}", val_html)
            for slot, label, _val, val_html in raw_metrics
        ]

        action_rows, control_rows = dashboard_button_groups(paused, anim_on, emojis=e)
        vid_id = (await self.ctx.db.get_setting("dashboard_video_file_id", "")) or ""
        vid_on = await self.ctx.get_bool_setting("dashboard_video_enabled", False)
        vid_kind = (await self.ctx.db.get_setting("dashboard_video_kind", "video")) or "video"
        blocks = build_rich_dashboard(
            title=title_plain,
            subtitle=sub_plain,
            metrics=metrics,
            metrics_html=metrics_html,
            note=note_plain,
            title_html=title_html,
            subtitle_html=sub_html,
            note_html=note_html,
            action_rows=action_rows,
            control_rows=control_rows,
            hero_video_file_id=vid_id if vid_on else "",
            hero_video_kind=vid_kind,
        )
        kb = action_rows + control_rows
        return blocks, kb

    async def show_video_menu(self, chat_id: int, msg_id: int | None = None) -> None:
        e = self.ctx.emojis
        vid_id = (await self.ctx.db.get_setting("dashboard_video_file_id", "")) or ""
        vid_on = await self.ctx.get_bool_setting("dashboard_video_enabled", False)
        vid_kind = (await self.ctx.db.get_setting("dashboard_video_kind", "video")) or "video"
        status_txt = "Set" if vid_id else "Not Set"
        disp_txt = "ON" if (vid_id and vid_on) else "OFF"
        type_txt = "GIF / Animation" if vid_kind == "animation" else "MP4 Video"
        tbl = rich_table(
            headers=[to_small_caps("Setting"), to_small_caps("Value")],
            rows=[
                (
                    (f"{e.get_unicode('media')} {to_small_caps('Video')}", f"{e.render_html('media')} {to_small_caps('Video')}"),
                    (status_txt, f"<b>{status_txt}</b>"),
                ),
                (
                    (f"{e.get_unicode('online' if (vid_id and vid_on) else 'pause')} {to_small_caps('Display')}", f"{e.render_html('online' if (vid_id and vid_on) else 'pause')} {to_small_caps('Display')}"),
                    (disp_txt, f"<b>{disp_txt}</b>"),
                ),
                (
                    (f"{e.get_unicode('spark')} {to_small_caps('Format')}", f"{e.render_html('spark')} {to_small_caps('Format')}"),
                    (type_txt if vid_id else "—", f"<b>{type_txt if vid_id else '—'}</b>"),
                ),
            ],
        )
        kb: List[List[Dict[str, Any]]] = [
            [icon_btn("Upload / Change Video", "vid:upload", "media", e, style="success")],
        ]
        if vid_id:
            kb.append([
                icon_btn(f"Video: {'ON' if vid_on else 'OFF'}", "vid:toggle", "online" if vid_on else "pause", e, style="success" if vid_on else "danger"),
                icon_btn("Preview", "vid:preview", "fire", e, style="primary"),
            ])
            kb.append([icon_btn("Remove Video", "vid:remove", "trash", e, style="danger")])
        kb.append([icon_btn("Dashboard", "dash:home", "home", e, style="primary")])
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Dashboard Video",
            title_html=f"{e.render_html('media')} {to_sans_bold('Dashboard Video Manager')}",
            table=tbl,
            quote="Yeh video main headline ke thik neeche show hogi. Bot DM me seedha koi bhi MP4 video ya GIF/animation upload kar sakte ho!",
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def show_trigger_words_menu(self, chat_id: int, msg_id: int | None = None, page: int = 0) -> None:
        e = self.ctx.emojis
        words = await self.ctx.db.list_trigger_words()
        per_page = 12
        total_pages = max(1, (len(words) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        chunk = words[page * per_page : (page + 1) * per_page]

        tbl = None
        if chunk:
            tbl = rich_table(
                headers=[to_small_caps("#"), to_small_caps("Trigger Word")],
                rows=[
                    (
                        str(page * per_page + idx + 1),
                        (str(item["word"]), f"<code>{html.escape(str(item['word']))}</code>"),
                    )
                    for idx, item in enumerate(chunk)
                ],
            )

        kb: List[List[Dict[str, Any]]] = [
            [icon_btn("Add Word", "trg:add", "add", e, style="success")],
        ]
        if chunk:
            # Compact 2-per-row tap-to-delete buttons
            row_buf: List[Dict[str, Any]] = []
            for item in chunk:
                label = str(item["word"])
                if len(label) > 16:
                    label = label[:15] + "…"
                row_buf.append(
                    icon_btn(
                        label,
                        f"trg:del:{item['id']}:{page}",
                        "trash",
                        e,
                        style="danger",
                        premium_font=False,
                    )
                )
                if len(row_buf) == 2:
                    kb.append(row_buf)
                    row_buf = []
            if row_buf:
                kb.append(row_buf)

        nav_row: List[Dict[str, Any]] = []
        if page > 0:
            nav_row.append(icon_btn("Prev", f"trg:page:{page - 1}", "back", e, style="primary"))
        if page < total_pages - 1:
            nav_row.append(icon_btn("Next", f"trg:page:{page + 1}", "arrow", e, style="primary"))
        if nav_row:
            kb.append(nav_row)

        if words:
            kb.append([icon_btn("Clear All", "trg:clear", "cancel", e, style="danger")])
        kb.append([icon_btn("Dashboard", "dash:home", "home", e, style="primary")])

        title_plain = f"Trigger Words ({len(words)})"
        title_html = f"{e.render_html('target')} {to_sans_bold(title_plain)}"
        if words:
            body_txt = f"Page {page + 1}/{total_pages}. Kisi bhi word button pe tap karke remove kar sakte ho."
            quote_txt = "Group me koi bhi ye word/phrase likhega (capital ya small — jaise 'hi', 'HI', 'Hi bhai'), bot seedha usko reply karke conversation start kar dega!"
        else:
            body_txt = "Abhi koi trigger word saved nahi hai. 'Add Word' dabake ek-ek karke jitne chahe words add karo!"
            quote_txt = "Case-insensitive matching active hai — 'hi' add karne pe 'hi', 'HI', 'Hi!' sab match honge."
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title=title_plain,
            title_html=title_html,
            table=tbl,
            body=body_txt,
            quote=quote_txt,
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def _play_intro_emoji(self, chat_id: int) -> None:
        e = self.ctx.emojis
        if not e.intro_enabled:
            return
        sent_msg = None
        try:
            if e.intro_sticker_id:
                sent_msg = await self.ctx.bot.send_sticker(chat_id, e.intro_sticker_id)
            elif e.intro_emoji_html:
                sent_msg = await self.ctx.bot.send_message(chat_id, e.intro_emoji_html, parse_mode="HTML")
        except Exception:
            sent_msg = None
        if sent_msg and sent_msg.get("message_id"):
            await asyncio.sleep(max(0.5, min(10.0, float(e.intro_duration))))
            await self.ctx.bot.delete_message(chat_id, int(sent_msg["message_id"]))

    async def show_dashboard(self, chat_id: int, animate: bool = False) -> None:
        if animate:
            if self.ctx.emojis.welcome_sticker_id:
                await self.ctx.bot.send_sticker(chat_id, self.ctx.emojis.welcome_sticker_id)
            else:
                await self._play_intro_emoji(chat_id)
        blocks, kb = await self._build_dashboard()
        welcome_banner = to_sans_bold("WELCOME BACK!")
        await self.ctx.bot.send_reveal_dashboard(
            chat_id,
            blocks,
            kb,
            animate=animate,
            welcome_text=welcome_banner if animate else "",
        )

    async def show_emoji_menu(self, chat_id: int, msg_id: int | None = None) -> None:
        e = self.ctx.emojis
        s = e.summary()
        intro_state = f"ON ({e.intro_duration:.1f}s)" if e.intro_enabled else "OFF"
        intro_val_html = e.intro_emoji_html or ("Sticker Set" if e.intro_sticker_id else "Not set")
        intro_val_plain = "Emoji" if e.intro_emoji_html else ("Sticker Set" if e.intro_sticker_id else "Not set")
        tbl = rich_table(
            headers=[to_small_caps("Item"), to_small_caps("Value")],
            rows=[
                (
                    (f"{e.get_unicode('spark')} {to_small_caps('Custom Emojis')}", f"{e.render_html('spark')} {to_small_caps('Custom Emojis')}"),
                    (f"{s['pool_size']}", f"<b>{s['pool_size']}</b>"),
                ),
                (
                    (f"{e.get_unicode('emoji')} {to_small_caps('Decorated Slots')}", f"{e.render_html('emoji')} {to_small_caps('Decorated Slots')}"),
                    (f"{s['bound_slots']} / {s['total_slots']}", f"<b>{s['bound_slots']} / {s['total_slots']}</b>"),
                ),
                (
                    (f"{e.get_unicode('rocket')} {to_small_caps('Intro Emoji')}", f"{e.render_html('rocket')} {to_small_caps('Intro Emoji')}"),
                    (f"{intro_state} ({intro_val_plain})", f"<b>{intro_state}</b> ({intro_val_html})"),
                ),
                (
                    (f"{e.get_unicode('fire')} {to_small_caps('Welcome Sticker')}", f"{e.render_html('fire')} {to_small_caps('Welcome Sticker')}"),
                    ("Set" if s["welcome_sticker"] else "Not set", f"{e.render_html('check')} Set" if s["welcome_sticker"] else "Not set"),
                ),
                (
                    (f"{e.get_unicode('bell')} {to_small_caps('Tag-Done Sticker')}", f"{e.render_html('bell')} {to_small_caps('Tag-Done Sticker')}"),
                    ("Set" if s["done_sticker"] else "Not set", f"{e.render_html('check')} Set" if s["done_sticker"] else "Not set"),
                ),
            ],
        )
        kb = [
            [
                icon_btn("Edit All Emojis", "emo:edit:0", "emoji", e, style="success"),
                icon_btn("Intro Emoji", "emo:intro", "rocket", e, style="primary"),
            ],
            [
                icon_btn("Import Emoji Pack", "emo:import_pack", "add", e, style="success"),
                icon_btn("Smart Match Msg", "emo:import_msg", "spark", e, style="primary"),
            ],
            [
                icon_btn("Welcome Sticker", "emo:set_welcome", "fire", e, style="primary"),
                icon_btn("Tag-Done Sticker", "emo:set_done", "bell", e, style="primary"),
            ],
            [
                icon_btn("Reset Defaults", "emo:reset_defaults", "refresh", e, style="primary"),
                icon_btn("Clear All", "emo:clear", "trash", e, style="danger"),
            ],
            [
                icon_btn("Dashboard", "dash:home", "home", e, style="primary"),
            ],
        ]
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Premium Emojis & Stickers",
            title_html=f"{e.render_html('spark')} {to_sans_bold('Premium Emojis & Stickers')} {e.render_html('gem')}",
            table=tbl,
            quote="28 curated Premium emojis pehle se loaded hain! Kisi bhi slot ko customize karne ke liye 'Edit All Emojis' dabayein.",
            quote_html=f"{e.render_html('star')} <i>28 curated Premium emojis pehle se loaded hain! Kisi bhi slot ko customize karne ke liye 'Edit All Emojis' dabayein.</i>",
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def show_emoji_slots(self, chat_id: int, msg_id: int, page: int = 0) -> None:
        e = self.ctx.emojis
        per_page = 10
        items = list(SLOT_LABELS.items())
        total_pages = max(1, (len(items) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        chunk = items[page * per_page : (page + 1) * per_page]

        kb: List[List[Dict[str, Any]]] = []
        for slot, label in chunk:
            short_lbl = f"{slot.upper()} — {label[:18]}"
            kb.append([
                icon_btn(
                    short_lbl,
                    f"emo:bind:{slot}:{page}",
                    slot,
                    e,
                    style="success" if e.get_id(slot) else "primary",
                )
            ])

        nav_row: List[Dict[str, Any]] = []
        if page > 0:
            nav_row.append(icon_btn("Prev", f"emo:edit:{page - 1}", "back", e, style="primary"))
        if page < total_pages - 1:
            nav_row.append(icon_btn("Next", f"emo:edit:{page + 1}", "arrow", e, style="primary"))
        if nav_row:
            kb.append(nav_row)

        kb.append([
            icon_btn("Reset Defaults", "emo:reset_defaults", "refresh", e, style="danger"),
            icon_btn("Emojis Menu", "emo:menu", "spark", e, style="primary"),
        ])
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title=f"Edit Bot Emojis ({page + 1}/{total_pages})",
            title_html=f"{e.render_html('emoji')} {to_sans_bold(f'Edit Bot Emojis ({page + 1}/{total_pages})')}",
            body=f"Total Editable Locations: {len(items)}. Kisi bhi slot pe tap karke Premium Custom Emoji, Sticker, ya normal emoji bhejein!",
            body_html=(
                f"Total Editable Locations: <b>{len(items)}</b><br>"
                "Kisi bhi slot pe tap karke <b>Premium Custom Emoji</b>, <b>Custom Emoji Sticker</b>, ya <b>normal emoji</b> bhejein!"
            ),
            quote="Green buttons = active Premium custom emoji ID.",
            quote_html=f"{e.render_html('gem')} <i>Green buttons = active Premium custom emoji ID.</i>",
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def show_intro_emoji_menu(self, chat_id: int, msg_id: int) -> None:
        e = self.ctx.emojis
        cur_disp = "(Sticker Set)" if e.intro_sticker_id else (e.intro_emoji_html or "Not set")
        cur_plain = "(Sticker Set)" if e.intro_sticker_id else ("Configured" if e.intro_emoji_html else "Not set")
        status_lbl = "Intro Emoji: ON" if e.intro_enabled else "Intro Emoji: OFF"
        dur_str = f"{e.intro_duration:.1f}s"
        tbl = rich_table(
            headers=[to_small_caps("Setting"), to_small_caps("Value")],
            rows=[
                (
                    (f"{e.get_unicode('rocket')} {to_small_caps('Current')}", f"{e.render_html('rocket')} {to_small_caps('Current')}"),
                    (cur_plain, cur_disp),
                ),
                (
                    (f"{e.get_unicode('anim')} {to_small_caps('Status')}", f"{e.render_html('anim')} {to_small_caps('Status')}"),
                    ("ON" if e.intro_enabled else "OFF", f"<b>{'ON' if e.intro_enabled else 'OFF'}</b>"),
                ),
                (
                    (f"{e.get_unicode('schedule')} {to_small_caps('Timing')}", f"{e.render_html('schedule')} {to_small_caps('Timing')}"),
                    (dur_str, f"<b>{dur_str}</b>"),
                ),
            ],
        )
        preset_row_1 = [
            icon_btn("0.5s", "emo:intro_dur:0.5", "schedule", e, style="success" if abs(e.intro_duration - 0.5) < 0.05 else "primary"),
            icon_btn("1.0s", "emo:intro_dur:1.0", "schedule", e, style="success" if abs(e.intro_duration - 1.0) < 0.05 else "primary"),
            icon_btn("1.5s", "emo:intro_dur:1.5", "schedule", e, style="success" if abs(e.intro_duration - 1.5) < 0.05 else "primary"),
        ]
        preset_row_2 = [
            icon_btn("2.0s", "emo:intro_dur:2.0", "schedule", e, style="success" if abs(e.intro_duration - 2.0) < 0.05 else "primary"),
            icon_btn("3.0s", "emo:intro_dur:3.0", "schedule", e, style="success" if abs(e.intro_duration - 3.0) < 0.05 else "primary"),
            icon_btn("5.0s", "emo:intro_dur:5.0", "schedule", e, style="success" if abs(e.intro_duration - 5.0) < 0.05 else "primary"),
        ]
        kb = [
            [icon_btn(status_lbl, "emo:intro_toggle", "online" if e.intro_enabled else "pause", e, style="success" if e.intro_enabled else "danger")],
            preset_row_1,
            preset_row_2,
            [icon_btn("Custom Timing", "emo:intro_dur_custom", "stats", e, style="primary")],
            [icon_btn("Emojis Menu", "emo:menu", "back", e, style="primary"), icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
        ]
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Intro Emoji Editor",
            title_html=f"{e.render_html('rocket')} {to_sans_bold('/start Intro Emoji Editor')}",
            table=tbl,
            body="Naya Single Emoji, Telegram Premium Custom Emoji, ya Sticker abhi bhejein!",
            body_html="Naya <b>Single Emoji</b>, <b>Telegram Premium Custom Emoji</b>, ya <b>Sticker</b> abhi bhejein:",
            quote="Default OFF hai. ON karne par /start ke start me yeh emoji set timing tak dikhega, phir delete hoga, phir bold Welcome animation & Dashboard aayega.",
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def _handle_message(self, message: Dict[str, Any]) -> None:
        chat = message.get("chat") or {}
        if chat.get("type") != "private":
            return
        user = message.get("from") or {}
        user_id = int(user.get("id", 0))
        chat_id = int(chat.get("id", 0))
        msg_id = int(message.get("message_id", 0))
        text = str(message.get("text") or "").strip()
        e = self.ctx.emojis

        if not await self.ctx.is_allowed(user_id, "any"):
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Access Denied",
                title_html=f"{e.render_html('ban')} {to_sans_bold('Access Denied')}",
                body="Ye admin-only bot hai.",
            )
            return

        if text.startswith("/start"):
            self.ctx.clear_state(user_id)
            anim_on = await self.ctx.get_bool_setting("start_animation", self.ctx.settings.default_start_animation)
            await self.show_dashboard(chat_id, animate=anim_on)
            return

        if text.startswith("/cancel"):
            self.ctx.clear_state(user_id)
            await self.ctx.accounts.cancel_login(user_id)
            await self.show_dashboard(chat_id, animate=False)
            return

        if await self.accounts_ui.handle_text(user_id, chat_id, msg_id, text):
            return
        if await self.tagger_ui.handle_message(user_id, chat_id, message):
            return

        state = self.ctx.states.get(user_id, "")
        if state == "trg_add":
            added, _wid, norm = await self.ctx.db.add_trigger_word(text)
            if not norm:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Empty Word",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('Empty Trigger Word')}",
                    body="Koi valid word ya phrase bhejein (jaise hi, hello, gm).",
                    rows=[[icon_btn("Done / View List", "trg:menu", "target", e, style="primary")]],
                )
                return
            all_words = await self.ctx.db.list_trigger_words()
            if added:
                title_plain = "Trigger Word Added!"
                title_html = f"{e.render_html('check')} {to_sans_bold(title_plain)}"
                body_plain = f"Added: {norm} (Total: {len(all_words)})"
                body_html = f"Added: <code>{html.escape(norm)}</code>  •  Total: <b>{len(all_words)}</b>"
            else:
                title_plain = "Already Added"
                title_html = f"{e.render_html('warn')} {to_sans_bold(title_plain)}"
                body_plain = f"'{norm}' pehle se list me hai! (Total: {len(all_words)})"
                body_html = f"<code>{html.escape(norm)}</code> pehle se list me hai!  •  Total: <b>{len(all_words)}</b>"
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title=title_plain,
                title_html=title_html,
                body=body_plain,
                body_html=body_html,
                quote="Agla word type karke bhejte raho (capital ya small farak nahi padta). Khatam hone pe 'Done / View List' dabao!",
                rows=[
                    [icon_btn("Done / View List", "trg:menu", "target", e, style="success")],
                    [icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
                ],
            )
            return
        elif state == "set_global_dm":
            await self.ctx.db.set_setting("global_dm_reply", text[:600])
            self.ctx.accounts.clear_dm_cooldowns()
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Updated",
                title_html=f"{e.render_html('check')} {to_sans_bold('Global DM Updated')}",
                body="Global DM Auto-Reply save ho gaya aur DM cooldown reset ho gaya!",
                rows=[[icon_btn("Dashboard", "dash:home", "home", e, style="success")]],
            )
        elif state == "set_log_channel":
            fwd_chat = (message.get("forward_origin") or {}).get("chat") or message.get("forward_from_chat")
            ch_id = None
            if fwd_chat and fwd_chat.get("id"):
                ch_id = int(fwd_chat["id"])
            elif text.lstrip("-").isdigit():
                ch_id = int(text)
            if not ch_id:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Invalid Channel",
                    title_html=f"{e.render_html('cancel')} {to_sans_bold('Invalid Channel')}",
                    body="Log channel se message forward karein ya numeric channel ID bhejein.",
                    rows=back_home_kb("set:backup_menu", e),
                )
                return
            await self.ctx.db.set_setting("log_channel_id", str(ch_id))
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Log Channel Set",
                title_html=f"{e.render_html('check')} {to_sans_bold('Log Channel Set')}",
                body=f"Channel ID: {ch_id}",
                body_html=f"Channel ID: <code>{ch_id}</code>",
                rows=[[icon_btn("Backup Menu", "set:backup_menu", "backup", e, style="primary"), icon_btn("Dashboard", "dash:home", "home", e, style="success")]],
            )
        elif state == "set_backup_restore":
            doc = message.get("document")
            if not doc:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Upload Required",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('Upload Required')}",
                    body="bot_backup_state.json file upload karein.",
                    body_html="<code>bot_backup_state.json</code> file upload karein.",
                    rows=back_home_kb("set:backup_menu", e),
                )
                return
            with tempfile.TemporaryDirectory() as tmpdir:
                dest = Path(tmpdir) / "restore.json"
                await self.ctx.bot.download_file(doc["file_id"], str(dest))
                snapshot = json.loads(dest.read_text(encoding="utf-8"))
            counts = await self.ctx.db.import_snapshot(snapshot)
            self.ctx.clear_state(user_id)
            await self.ctx.accounts.start_all()
            tbl = rich_table(
                headers=[to_small_caps("Table"), to_small_caps("Restored")],
                rows=[
                    ((f"{e.get_unicode('accounts')} {to_small_caps('Accounts')}", f"{e.render_html('accounts')} {to_small_caps('Accounts')}"), str(counts["accounts"])),
                    ((f"{e.get_unicode('group')} {to_small_caps('Groups')}", f"{e.render_html('group')} {to_small_caps('Groups')}"), str(counts["group_configs"])),
                    ((f"{e.get_unicode('backup')} {to_small_caps('Settings')}", f"{e.render_html('backup')} {to_small_caps('Settings')}"), str(counts["settings"])),
                ],
            )
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Backup Restored",
                title_html=f"{e.render_html('check')} {to_sans_bold('Backup Restored!')}",
                table=tbl,
                rows=[[icon_btn("Dashboard", "dash:home", "home", e, style="success")]],
            )
        elif state == "adm_add_id":
            if not text.isdigit():
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Invalid User ID",
                    title_html=f"{e.render_html('cancel')} {to_sans_bold('Invalid User ID')}",
                    body="Valid numeric Telegram User ID bhejein.",
                    rows=back_home_kb("adm:list", e),
                )
                return
            uid = int(text)
            await self.ctx.db.upsert_sub_admin(uid, f"Admin {uid}", ["accounts", "tagger", "personas"])
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Sub-Admin Added",
                title_html=f"{e.render_html('check')} {to_sans_bold('Sub-Admin Added')}",
                body=f"Sub-admin {uid} added!",
                body_html=f"Sub-admin <code>{uid}</code> added!",
                rows=[[icon_btn("Manage Sub-Admins", "adm:list", "crown", e, style="success")]],
            )
        elif state == "emo_import_pack":
            short_name = extract_pack_short_name(text)
            if not short_name:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Invalid Pack Link",
                    title_html=f"{e.render_html('cancel')} {to_sans_bold('Invalid Pack Link')}",
                    body="Valid pack link bhejein (e.g. https://t.me/addemoji/PackName) ya short name.",
                    body_html="Valid pack link bhejein (e.g. <code>https://t.me/addemoji/PackName</code>) ya short name.",
                    rows=back_home_kb("emo:menu", e),
                )
                return
            try:
                sset = await self.ctx.bot.get_sticker_set(short_name)
                stickers = list(sset.get("stickers") or [])
                pairs = [
                    (str(st.get("emoji") or "✨"), str(st["custom_emoji_id"]))
                    for st in stickers
                    if st.get("custom_emoji_id")
                ]
                stats = self.ctx.emojis.add_pairs(pairs)
                await self.ctx.emojis.save()
                self.ctx.clear_state(user_id)
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Pack Imported",
                    title_html=f"{e.render_html('check')} {to_sans_bold('Pack Imported!')}",
                    body=f"Pack {short_name} se {stats['added']} custom emojis save hue! {stats['matched_slots']} slots auto-matched.",
                    body_html=(
                        f"Pack <b>{html.escape(short_name)}</b> se <b>{stats['added']}</b> custom emojis save hue!<br>"
                        f"{e.render_html('target')} <b>{stats['matched_slots']}</b> UI slots exact meaning ke hisaab se auto-bind hue."
                    ),
                    quote="Baaki slots clean defaults pe hain — chaho to 'Edit All Emojis' se manually bind kar lo.",
                    rows=[[icon_btn("Edit All Emojis", "emo:edit:0", "emoji", e, style="success"), icon_btn("Emojis Menu", "emo:menu", "spark", e, style="primary")]],
                )
            except Exception as exc:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Pack Fetch Error",
                    title_html=f"{e.render_html('cancel')} {to_sans_bold('Pack Fetch Error')}",
                    body=str(exc),
                    body_html=f"<code>{html.escape(str(exc))}</code>",
                    rows=back_home_kb("emo:menu", e),
                )
        elif state == "emo_import_msg":
            pairs = extract_custom_emojis_from_message(message)
            if not pairs:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="No Custom Emojis",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('No Custom Emojis')}",
                    body="Is message me koi Telegram Premium custom emoji nahi mila.",
                    rows=back_home_kb("emo:menu", e),
                )
                return
            stats = self.ctx.emojis.add_pairs(pairs)
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Emojis Saved",
                title_html=f"{e.render_html('check')} {to_sans_bold('Emojis Saved!')}",
                body=f"{stats['added']} custom emojis saved, {stats['matched_slots']} meaning-matched slots updated!",
                body_html=f"<b>{stats['added']}</b> custom emojis saved, <b>{stats['matched_slots']}</b> meaning-matched slots updated!",
                rows=[[icon_btn("Edit All Emojis", "emo:edit:0", "emoji", e, style="success"), icon_btn("Emojis Menu", "emo:menu", "spark", e, style="primary")]],
            )
        elif state.startswith("emo_bind:"):
            parts = state.split(":")
            slot = parts[1]
            page_s = parts[2] if len(parts) > 2 else "0"
            if text.upper() == "CLEAR":
                self.ctx.emojis.clear_slot(slot)
                await self.ctx.emojis.save()
                self.ctx.clear_state(user_id)
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Slot Reset",
                    title_html=f"{e.render_html('check')} {to_sans_bold('Slot Reset')}",
                    body=f"Slot {SLOT_LABELS.get(slot, slot)} default pe reset ho gaya.",
                    body_html=f"Slot <b>{html.escape(SLOT_LABELS.get(slot, slot))}</b> default pe reset ho gaya.",
                    rows=[[icon_btn("Emoji List", f"emo:edit:{page_s}", "back", e, style="primary")]],
                )
                return
            pairs = extract_custom_emojis_from_message(message)
            if pairs:
                fb, eid = pairs[0]
                self.ctx.emojis.set_slot(slot, eid, base_emoji=fb)
            elif text:
                self.ctx.emojis.set_slot_unicode(slot, text)
            else:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Invalid Emoji",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('Invalid Emoji')}",
                    body="Ek Telegram Premium custom emoji, custom-emoji sticker, ya normal emoji bhejein (ya CLEAR likhein).",
                    body_html="Ek Telegram Premium custom emoji, custom-emoji sticker, ya normal emoji bhejein (ya <code>CLEAR</code> likhein).",
                    rows=back_home_kb(f"emo:edit:{page_s}", e),
                )
                return
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            rendered = self.ctx.emojis.render_html(slot)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Slot Updated",
                title_html=f"{e.render_html('check')} {to_sans_bold('Slot Updated!')}",
                body=f"Slot {SLOT_LABELS.get(slot, slot)} updated!",
                body_html=f"Slot <b>{html.escape(SLOT_LABELS.get(slot, slot))}</b> updated to {rendered}!",
                rows=[[icon_btn("Emoji List", f"emo:edit:{page_s}", "back", e, style="success"), icon_btn("Dashboard", "dash:home", "home", e, style="primary")]],
            )
        elif state == "emo_set_intro":
            pairs = extract_custom_emojis_from_message(message)
            stk = message.get("sticker")
            if pairs:
                fb, eid = pairs[0]
                self.ctx.emojis.intro_emoji_html = f'<tg-emoji emoji-id="{html.escape(eid)}">{html.escape(fb)}</tg-emoji>'
                self.ctx.emojis.intro_sticker_id = ""
            elif stk and stk.get("file_id"):
                self.ctx.emojis.intro_sticker_id = str(stk["file_id"])
                self.ctx.emojis.intro_emoji_html = ""
            elif text:
                self.ctx.emojis.intro_emoji_html = html.escape(text[:16])
                self.ctx.emojis.intro_sticker_id = ""
            else:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Invalid Intro Emoji",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('Invalid Intro Emoji')}",
                    body="Valid emoji, Premium custom emoji, ya sticker bhejein!",
                    rows=back_home_kb("emo:intro", e),
                )
                return
            self.ctx.emojis.intro_enabled = True
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Intro Emoji Saved",
                title_html=f"{e.render_html('check')} {to_sans_bold('Intro Emoji Saved!')}",
                body=f"/start Intro Emoji save & enable ho gaya ({self.ctx.emojis.intro_duration:.1f}s)!",
                rows=[[icon_btn("Intro Settings", "emo:intro", "rocket", e, style="success"), icon_btn("Dashboard", "dash:home", "home", e, style="primary")]],
            )
        elif state == "emo_set_intro_dur":
            try:
                dur = float(text.lower().rstrip("s").strip())
            except ValueError:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Invalid Timing",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('Invalid Timing')}",
                    body="0.5 se 10 ke beech seconds bhejein (e.g. 1.5, 2, 3.5).",
                    rows=back_home_kb("emo:intro", e),
                )
                return
            if not 0.5 <= dur <= 10.0:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Out of Range",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('Timing Out of Range')}",
                    body="Timing 0.5s se 10.0s ke beech honi chahiye.",
                    rows=back_home_kb("emo:intro", e),
                )
                return
            self.ctx.emojis.intro_duration = round(dur, 1)
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Timing Updated",
                title_html=f"{e.render_html('check')} {to_sans_bold('Timing Updated!')}",
                body=f"Intro Emoji timing set to {self.ctx.emojis.intro_duration:.1f}s!",
                body_html=f"Intro Emoji timing set to <b>{self.ctx.emojis.intro_duration:.1f}s</b>!",
                rows=[[icon_btn("Intro Settings", "emo:intro", "rocket", e, style="success"), icon_btn("Dashboard", "dash:home", "home", e, style="primary")]],
            )
        elif state in {"emo_set_welcome", "emo_set_done"}:
            stk = message.get("sticker")
            if not stk or not stk.get("file_id"):
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Sticker Required",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('Sticker Required')}",
                    body="Koi bhi Telegram sticker send/forward karein!",
                    rows=back_home_kb("emo:menu", e),
                )
                return
            if state == "emo_set_welcome":
                self.ctx.emojis.welcome_sticker_id = str(stk["file_id"])
                lbl = "Welcome Sticker"
            else:
                self.ctx.emojis.done_sticker_id = str(stk["file_id"])
                lbl = "Tag-Done Sticker"
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Sticker Saved",
                title_html=f"{e.render_html('check')} {to_sans_bold(f'{lbl} Saved!')}",
                body=f"{lbl} set ho gaya!",
                rows=[[icon_btn("Emojis Menu", "emo:menu", "spark", e, style="success"), icon_btn("Dashboard", "dash:home", "home", e, style="primary")]],
            )
        elif state == "vid_waiting_upload":
            vid_obj = message.get("video")
            anim_obj = message.get("animation")
            doc_obj = message.get("document")
            file_id = ""
            kind = "video"
            if vid_obj and vid_obj.get("file_id"):
                file_id = str(vid_obj["file_id"])
                kind = "video"
            elif anim_obj and anim_obj.get("file_id"):
                file_id = str(anim_obj["file_id"])
                kind = "animation"
            elif doc_obj and doc_obj.get("file_id") and str(doc_obj.get("mime_type", "")).startswith("video/"):
                file_id = str(doc_obj["file_id"])
                kind = "video"
            if not file_id:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Video Required",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('Video Required')}",
                    body="Koi bhi MP4 video ya GIF/animation send karein!",
                    rows=back_home_kb("vid:menu", e),
                )
                return
            await self.ctx.db.set_setting("dashboard_video_file_id", file_id)
            await self.ctx.db.set_setting("dashboard_video_kind", kind)
            await self.ctx.db.set_setting("dashboard_video_enabled", "1")
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Video Saved!",
                title_html=f"{e.render_html('check')} {to_sans_bold('Dashboard Video Saved!')}",
                body="Video main headline ke thik neeche ON ho gayi hai! Neeche se dashboard dekh sakte ho.",
                rows=[
                    [icon_btn("View Dashboard", "dash:home", "home", e, style="success")],
                    [icon_btn("Video Settings", "vid:menu", "media", e, style="primary")],
                ],
            )

    async def _handle_callback(self, cb: Dict[str, Any]) -> None:
        cb_id = str(cb["id"])
        user_id = int((cb.get("from") or {}).get("id", 0))
        msg = cb.get("message") or {}
        chat_id = int((msg.get("chat") or {}).get("id", 0))
        msg_id = int(msg.get("message_id", 0))
        data = str(cb.get("data") or "")
        e = self.ctx.emojis

        if not await self.ctx.is_allowed(user_id, "any"):
            await self.ctx.bot.answer_callback(cb_id, "Admin only!", show_alert=True)
            return

        if await self.accounts_ui.handle_callback(cb_id, user_id, chat_id, msg_id, data):
            return
        if await self.tagger_ui.handle_callback(cb_id, user_id, chat_id, msg_id, data):
            return

        if data == "dash:home":
            self.ctx.clear_state(user_id)
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.delete_message(chat_id, msg_id)
            await self.show_dashboard(chat_id, animate=False)
        elif data == "trg:menu":
            self.ctx.clear_state(user_id)
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_trigger_words_menu(chat_id, msg_id, page=0)
        elif data.startswith("trg:page:"):
            self.ctx.clear_state(user_id)
            page = int(data.split(":")[2]) if data.split(":")[2].isdigit() else 0
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_trigger_words_menu(chat_id, msg_id, page=page)
        elif data == "trg:add":
            self.ctx.states[user_id] = "trg_add"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Add Trigger Words",
                title_html=f"{e.render_html('add')} {to_sans_bold('Add Trigger Words')}",
                body="Ek-ek karke word ya phrase bhejein (jaise: hi, hello, gm, kaise ho). Jitne chahe utne add kar sakte ho!",
                quote="Capital ya small farak nahi padta — 'hi' add karoge to 'hi', 'HI', 'Hi!' sab pe bot direct reply karega.",
                rows=[
                    [icon_btn("Done / View List", "trg:menu", "target", e, style="success")],
                    [icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
                ],
                replace_msg_id=msg_id,
            )
        elif data.startswith("trg:del:"):
            parts = data.split(":")
            word_id = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
            page = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 0
            if word_id:
                await self.ctx.db.delete_trigger_word(word_id)
            await self.ctx.bot.answer_callback(cb_id, "Trigger word removed!")
            await self.show_trigger_words_menu(chat_id, msg_id, page=page)
        elif data == "trg:clear":
            await self.ctx.db.clear_trigger_words()
            await self.ctx.bot.answer_callback(cb_id, "All trigger words cleared!", show_alert=True)
            await self.show_trigger_words_menu(chat_id, msg_id, page=0)
        elif data == "vid:menu":
            self.ctx.clear_state(user_id)
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_video_menu(chat_id, msg_id)
        elif data == "vid:upload":
            self.ctx.states[user_id] = "vid_waiting_upload"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Upload Dashboard Video",
                title_html=f"{e.render_html('media')} {to_sans_bold('Upload Dashboard Video')}",
                body="Abhi is DM me koi bhi MP4 Video ya GIF/Animation bhejein — send karte hi dashboard headline ke thik neeche set ho jayegi!",
                rows=back_home_kb("vid:menu", e),
                replace_msg_id=msg_id,
            )
        elif data == "vid:toggle":
            curr = await self.ctx.get_bool_setting("dashboard_video_enabled", False)
            await self.ctx.db.set_setting("dashboard_video_enabled", "0" if curr else "1")
            await self.ctx.bot.answer_callback(cb_id, f"Dashboard Video: {'OFF' if curr else 'ON'}", show_alert=True)
            await self.show_video_menu(chat_id, msg_id)
        elif data == "vid:preview":
            vid_id = (await self.ctx.db.get_setting("dashboard_video_file_id", "")) or ""
            vid_kind = (await self.ctx.db.get_setting("dashboard_video_kind", "video")) or "video"
            await self.ctx.bot.answer_callback(cb_id, "Sending preview..." if vid_id else "No video set!")
            if vid_id:
                await self.ctx.bot.send_media(chat_id, vid_id, kind=vid_kind, caption="🎬 <b>Current Dashboard Video Preview</b>")
        elif data == "vid:remove":
            await self.ctx.db.set_setting("dashboard_video_file_id", "")
            await self.ctx.db.set_setting("dashboard_video_enabled", "0")
            await self.ctx.bot.answer_callback(cb_id, "Dashboard video removed!", show_alert=True)
            await self.show_video_menu(chat_id, msg_id)
        elif data == "dash:pause_all":
            await self.ctx.accounts.set_global_paused(True)
            await self.ctx.bot.answer_callback(cb_id, "All AI replies paused!", show_alert=True)
            await self.ctx.bot.delete_message(chat_id, msg_id)
            await self.show_dashboard(chat_id, animate=False)
        elif data == "dash:resume_all":
            await self.ctx.accounts.set_global_paused(False)
            await self.ctx.bot.answer_callback(cb_id, "All AI replies resumed!", show_alert=True)
            await self.ctx.bot.delete_message(chat_id, msg_id)
            await self.show_dashboard(chat_id, animate=False)
        elif data == "set:toggle_anim":
            curr = await self.ctx.get_bool_setting("start_animation", self.ctx.settings.default_start_animation)
            await self.ctx.db.set_setting("start_animation", "0" if curr else "1")
            await self.ctx.bot.answer_callback(cb_id, f"Start animation: {'OFF' if curr else 'ON'}")
            await self.ctx.bot.delete_message(chat_id, msg_id)
            await self.show_dashboard(chat_id, animate=False)
        elif data == "set:global_dm":
            curr = await self.ctx.db.get_setting("global_dm_reply", self.ctx.settings.default_global_dm_reply)
            self.ctx.states[user_id] = "set_global_dm"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Global DM Auto-Reply",
                title_html=f"{e.render_html('dm')} {to_sans_bold('Global DM Auto-Reply')}",
                quote=curr or "(Not set)",
                quote_html=f"<i>{html.escape(curr or '(Not set)')}</i>",
                body="Naya global DM reply message bhejein:",
                rows=back_home_kb("dash:home", e),
                replace_msg_id=msg_id,
            )
        elif data == "set:backup_menu":
            if not await self.ctx.is_allowed(user_id, "backup"):
                await self.ctx.bot.answer_callback(cb_id, "Permission denied", show_alert=True)
                return
            ch = await self.ctx.backup.get_log_channel()
            interval = await self.ctx.db.get_setting("backup_interval_mins", "0")
            tbl = rich_table(
                headers=[to_small_caps("Setting"), to_small_caps("Value")],
                rows=[
                    ((f"{e.get_unicode('log')} {to_small_caps('Log Channel')}", f"{e.render_html('log')} {to_small_caps('Log Channel')}"), (str(ch or "Not set"), f"<code>{html.escape(str(ch or 'Not set'))}</code>")),
                    ((f"{e.get_unicode('schedule')} {to_small_caps('Auto-Backup')}", f"{e.render_html('schedule')} {to_small_caps('Auto-Backup')}"), (f"{interval} mins", f"<b>{html.escape(str(interval))} mins</b>")),
                ],
            )
            kb = [
                [
                    icon_btn("Send Dual Backup", "set:backup_now", "backup", e, style="success"),
                    icon_btn("Restore JSON", "set:backup_restore", "restore", e, style="primary"),
                ],
                [
                    icon_btn("Auto: OFF", "set:bkp_int:0", "pause", e, style="danger"),
                    icon_btn("60m", "set:bkp_int:60", "schedule", e, style="primary"),
                    icon_btn("6h", "set:bkp_int:360", "schedule", e, style="primary"),
                ],
                [
                    icon_btn("Set Log Channel", "set:log_ch", "log", e, style="primary"),
                    icon_btn("Dashboard", "dash:home", "home", e, style="primary"),
                ],
            ]
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Backup & Log Channel",
                title_html=f"{e.render_html('backup')} {to_sans_bold('Backup & Log Channel')}",
                table=tbl,
                rows=kb,
                replace_msg_id=msg_id,
            )
        elif data == "set:backup_now":
            await self.ctx.bot.answer_callback(cb_id, "Sending backup...")
            target = await self.ctx.backup.get_log_channel() or chat_id
            await self.ctx.backup.send_dual_backup(target, prefix="Manual Dual Backup")
        elif data.startswith("set:bkp_int:"):
            mins = data.split(":")[2]
            await self.ctx.db.set_setting("backup_interval_mins", mins)
            await self.ctx.bot.answer_callback(cb_id, f"Auto-backup set to {mins}m")
            await self._handle_callback({**cb, "data": "set:backup_menu"})
        elif data == "set:log_ch":
            self.ctx.states[user_id] = "set_log_channel"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Set Log Channel",
                title_html=f"{e.render_html('log')} {to_sans_bold('Set Log Channel')}",
                body="Log channel se koi ek message forward karein ya numeric channel ID bhejein:",
                rows=back_home_kb("set:backup_menu", e),
                replace_msg_id=msg_id,
            )
        elif data == "set:backup_restore":
            self.ctx.states[user_id] = "set_backup_restore"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Restore Backup JSON",
                title_html=f"{e.render_html('restore')} {to_sans_bold('Restore Backup JSON')}",
                body="bot_backup_state.json file yahan upload karein:",
                body_html="<code>bot_backup_state.json</code> file yahan upload karein:",
                rows=back_home_kb("set:backup_menu", e),
                replace_msg_id=msg_id,
            )
        elif data == "adm:list":
            if not await self.ctx.is_allowed(user_id, "admins"):
                await self.ctx.bot.answer_callback(cb_id, "Permission denied", show_alert=True)
                return
            admins = await self.ctx.db.list_sub_admins()
            tbl = rich_table(
                headers=[to_small_caps("User ID"), to_small_caps("Perms")],
                rows=[
                    ((f"{e.get_unicode('accounts')} {a['user_id']}", f"{e.render_html('accounts')} <code>{a['user_id']}</code>"), f"{len(a['permissions'])}")
                    for a in admins
                ],
            ) if admins else None
            kb = [[icon_btn(f"{a['user_id']} ({len(a['permissions'])})", f"adm:edit:{a['user_id']}", "accounts", e, style="primary")] for a in admins]
            kb.append([
                icon_btn("Add Sub-Admin", "adm:add", "add", e, style="success"),
                icon_btn("Dashboard", "dash:home", "home", e, style="primary"),
            ])
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title=f"Sub-Admins ({len(admins)})",
                title_html=f"{e.render_html('crown')} {to_sans_bold(f'Sub-Admins ({len(admins)})')}",
                table=tbl,
                body="Tap karke permissions toggle karein." if admins else "Abhi koi sub-admin nahi hai.",
                rows=kb,
                replace_msg_id=msg_id,
            )
        elif data == "adm:add":
            self.ctx.states[user_id] = "adm_add_id"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Add Sub-Admin",
                title_html=f"{e.render_html('add')} {to_sans_bold('Add Sub-Admin')}",
                body="Naye Sub-Admin ka numeric User ID bhejein:",
                rows=back_home_kb("adm:list", e),
                replace_msg_id=msg_id,
            )
        elif data.startswith("adm:edit:"):
            target_uid = int(data.split(":")[2])
            perms = set(await self.ctx.db.get_sub_admin_perms(target_uid) or [])
            kb = [
                [
                    icon_btn(
                        label,
                        f"adm:tgl:{target_uid}:{code}",
                        "check" if code in perms else "cancel",
                        e,
                        style="success" if code in perms else "primary",
                    )
                ]
                for code, label in ADMIN_PERMISSIONS
            ]
            kb.append([icon_btn("Remove Sub-Admin", f"adm:del:{target_uid}", "trash", e, style="danger")])
            kb.append([icon_btn("Sub-Admins", "adm:list", "back", e, style="primary"), icon_btn("Dashboard", "dash:home", "home", e, style="primary")])
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title=f"Permissions: {target_uid}",
                title_html=f"{e.render_html('admin')} {to_sans_bold(f'Permissions: {target_uid}')}",
                body="Tap karke permission ON/OFF karein.",
                rows=kb,
                replace_msg_id=msg_id,
            )
        elif data.startswith("adm:tgl:"):
            _, _, uid_s, code = data.split(":")
            target_uid = int(uid_s)
            perms = set(await self.ctx.db.get_sub_admin_perms(target_uid) or [])
            if code in perms:
                perms.remove(code)
            else:
                perms.add(code)
            await self.ctx.db.upsert_sub_admin(target_uid, f"Admin {target_uid}", list(perms))
            await self.ctx.bot.answer_callback(cb_id, "Updated!")
            await self._handle_callback({**cb, "data": f"adm:edit:{target_uid}"})
        elif data == "emo:menu":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_emoji_menu(chat_id, msg_id)
        elif data == "emo:import_pack":
            self.ctx.states[user_id] = "emo_import_pack"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Import Emoji Pack",
                title_html=f"{e.render_html('add')} {to_sans_bold('Import Custom Emoji Pack')}",
                body="Koi bhi Telegram emoji pack link bhejein (e.g. https://t.me/addemoji/PackName):",
                body_html="Koi bhi Telegram emoji pack link bhejein (e.g. <code>https://t.me/addemoji/PackName</code>):",
                rows=back_home_kb("emo:menu", e),
                replace_msg_id=msg_id,
            )
        elif data == "emo:import_msg":
            self.ctx.states[user_id] = "emo_import_msg"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Smart Match Emojis",
                title_html=f"{e.render_html('spark')} {to_sans_bold('Send Custom Emojis')}",
                body="Ek hi message me apne favorite Telegram Premium custom emojis bhej dein—bot unke real IDs auto-extract karke matching slots me laga dega!",
                rows=back_home_kb("emo:menu", e),
                replace_msg_id=msg_id,
            )
        elif data == "emo:slots":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_emoji_slots(chat_id, msg_id, page=0)
        elif data.startswith("emo:edit:"):
            page = int(data.split(":")[2]) if data.split(":")[2].isdigit() else 0
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_emoji_slots(chat_id, msg_id, page=page)
        elif data.startswith("emo:bind:"):
            parts = data.split(":")
            slot = parts[2]
            page_s = parts[3] if len(parts) > 3 else "0"
            self.ctx.states[user_id] = f"emo_bind:{slot}:{page_s}"
            await self.ctx.bot.answer_callback(cb_id)
            cur = self.ctx.emojis.render_html(slot)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title=f"Edit Emoji: {slot.upper()}",
                title_html=f"{cur} {to_sans_bold(f'Edit Emoji: {slot.upper()}')}",
                body=f"Location: {SLOT_LABELS.get(slot, slot)}. Naya Premium Custom Emoji, Sticker, ya normal emoji bhejein!",
                body_html=(
                    f"{e.render_html('pin')} {html.escape(SLOT_LABELS.get(slot, slot))}<br>"
                    f"Current: {cur}<br><br>"
                    "Naya <b>Premium Custom Emoji</b>, <b>Custom Emoji Sticker</b>, ya <b>normal emoji</b> bhejein!"
                ),
                quote="Default Unicode pe wapas jaane ke liye CLEAR likhein.",
                rows=back_home_kb(f"emo:edit:{page_s}", e),
                replace_msg_id=msg_id,
            )
        elif data == "emo:intro":
            self.ctx.states[user_id] = "emo_set_intro"
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_intro_emoji_menu(chat_id, msg_id)
        elif data == "emo:intro_toggle":
            self.ctx.emojis.intro_enabled = not self.ctx.emojis.intro_enabled
            await self.ctx.emojis.save()
            await self.ctx.bot.answer_callback(
                cb_id, f"Intro Emoji: {'ON' if self.ctx.emojis.intro_enabled else 'OFF'}", show_alert=True
            )
            await self.show_intro_emoji_menu(chat_id, msg_id)
        elif data.startswith("emo:intro_dur:"):
            try:
                dur = max(0.5, min(10.0, float(data.split(":")[2])))
            except (IndexError, ValueError):
                dur = 1.8
            self.ctx.emojis.intro_duration = round(dur, 1)
            await self.ctx.emojis.save()
            await self.ctx.bot.answer_callback(cb_id, f"Intro timing: {self.ctx.emojis.intro_duration:.1f}s")
            await self.show_intro_emoji_menu(chat_id, msg_id)
        elif data == "emo:intro_dur_custom":
            self.ctx.states[user_id] = "emo_set_intro_dur"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Custom Intro Timing",
                title_html=f"{e.render_html('schedule')} {to_sans_bold('Custom Intro Timing')}",
                body="Seconds me timing bhejein (0.5 se 10.0 tak, jaise 1.5, 2, ya 4):",
                rows=back_home_kb("emo:intro", e),
                replace_msg_id=msg_id,
            )
        elif data == "emo:autofill":
            bound = self.ctx.emojis.match_pool_semantically()
            await self.ctx.emojis.save()
            await self.ctx.bot.answer_callback(cb_id, f"Semantically matched {bound} slots (no random emojis)!", show_alert=True)
            await self.show_emoji_menu(chat_id, msg_id)
        elif data == "emo:reset_defaults":
            await self.ctx.emojis.reset_to_defaults()
            await self.ctx.bot.answer_callback(cb_id, "Restored 28 curated Premium emojis!", show_alert=True)
            await self.show_emoji_menu(chat_id, msg_id)
        elif data == "emo:set_welcome":
            self.ctx.states[user_id] = "emo_set_welcome"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Welcome Sticker",
                title_html=f"{e.render_html('fire')} {to_sans_bold('Set Welcome Sticker')}",
                body="Koi bhi Premium/animated sticker bhejein jo /start pe dikhe:",
                rows=back_home_kb("emo:menu", e),
                replace_msg_id=msg_id,
            )
        elif data == "emo:set_done":
            self.ctx.states[user_id] = "emo_set_done"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Tag-Done Sticker",
                title_html=f"{e.render_html('rocket')} {to_sans_bold('Set Tag-Done Sticker')}",
                body="Koi bhi Premium/animated sticker bhejein jo Tagging Complete hone pe bheja jaye:",
                rows=back_home_kb("emo:menu", e),
                replace_msg_id=msg_id,
            )
        elif data == "emo:clear":
            await self.ctx.emojis.clear()
            await self.ctx.bot.answer_callback(cb_id, "Cleared custom emoji IDs!", show_alert=True)
            await self.show_emoji_menu(chat_id, msg_id)
        elif data.startswith("adm:del:"):
            target_uid = int(data.split(":")[2])
            await self.ctx.db.delete_sub_admin(target_uid)
            await self.ctx.bot.answer_callback(cb_id, "Removed!")
            await self._handle_callback({**cb, "data": "adm:list"})
