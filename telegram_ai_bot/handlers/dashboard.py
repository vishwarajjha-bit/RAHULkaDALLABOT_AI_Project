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
    build_inline_button as btn,
    build_rich_dashboard,
    to_sans_bold,
    to_sans_bold_italic,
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

        action_rows, control_rows = dashboard_button_groups(
            self.ctx.accounts.global_paused, anim_on, emojis=e
        )
        blocks = build_rich_dashboard(
            title=title_plain,
            subtitle=sub_plain,
            metrics=[
                (f"{e.get_unicode('accounts')} Accounts Online", f"{online_count} / {len(accounts)}"),
                (f"{e.get_unicode('chat')} Active AI Groups", f"{active_groups}"),
                (f"{e.get_unicode('schedule')} Pending Schedules", f"{len(schedules)}"),
                (f"{e.get_unicode('spark')} Premium Emojis", f"{emo_stats['pool_size']} ({emo_stats['bound_slots']}/{emo_stats['total_slots']})"),
                (f"{e.get_unicode('fire')} APInex Model", self.ctx.settings.apinex_model),
                (f"{e.get_unicode('online') if not self.ctx.accounts.global_paused else e.get_unicode('pause')} Status", "Paused" if self.ctx.accounts.global_paused else "Active"),
            ],
            note=note_plain,
            title_html=title_html,
            subtitle_html=sub_html,
            note_html=note_html,
            action_rows=action_rows,
            control_rows=control_rows,
        )
        kb = action_rows + control_rows
        return blocks, kb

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
            await asyncio.sleep(1.8)
            await self.ctx.bot.delete_message(chat_id, int(sent_msg["message_id"]))

    async def show_dashboard(self, chat_id: int, animate: bool = False) -> None:
        if animate:
            if self.ctx.emojis.welcome_sticker_id:
                await self.ctx.bot.send_sticker(chat_id, self.ctx.emojis.welcome_sticker_id)
            else:
                await self._play_intro_emoji(chat_id)
        blocks, kb = await self._build_dashboard()
        await self.ctx.bot.send_reveal_dashboard(chat_id, blocks, kb, animate=animate)

    async def show_emoji_menu(self, chat_id: int, msg_id: int | None = None) -> None:
        e = self.ctx.emojis
        s = e.summary()
        intro_state = "ON" if e.intro_enabled else "OFF"
        txt = (
            f"<b>{e.render_html('spark')} Premium Emojis &amp; Stickers Manager {e.render_html('gem')}</b>\n\n"
            f"• Loaded Real Custom Emojis: <b>{s['pool_size']}</b>\n"
            f"• Decorated UI Slots: <b>{s['bound_slots']} / {s['total_slots']}</b>\n"
            f"• /start Intro Emoji: <b>{intro_state}</b> ({e.intro_emoji_html or ('Sticker' if e.intro_sticker_id else 'Not set')})\n"
            f"• Welcome Sticker: <b>{'Set ✅' if s['welcome_sticker'] else 'Not set'}</b>\n"
            f"• Tag-Done Sticker: <b>{'Set ✅' if s['done_sticker'] else 'Not set'}</b>\n\n"
            "<i>Tip: 28 curated Premium emojis pehle se loaded hain! Kisi bhi slot ko customize karne ke liye 'Edit All Emojis' dabayein.</i>"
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
                btn("🏠 Dashboard", "dash:home", style="primary"),
            ],
        ]
        if msg_id:
            await self.ctx.bot.edit_message(chat_id, msg_id, txt, buttons=kb)
        else:
            await self.ctx.bot.send_message(chat_id, txt, buttons=kb)

    async def show_emoji_slots(self, chat_id: int, msg_id: int, page: int = 0) -> None:
        e = self.ctx.emojis
        per_page = 10
        items = list(SLOT_LABELS.items())
        total_pages = max(1, (len(items) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        chunk = items[page * per_page : (page + 1) * per_page]

        kb: List[List[Dict[str, Any]]] = []
        for slot, label in chunk:
            badge = "💎" if e.get_id(slot) else e.get_unicode(slot)
            kb.append([btn(f"{badge} {slot.upper()} — {label}", f"emo:bind:{slot}:{page}", style="success" if e.get_id(slot) else "primary")])

        nav_row: List[Dict[str, Any]] = []
        if page > 0:
            nav_row.append(btn("⬅️ Prev", f"emo:edit:{page - 1}", style="primary"))
        if page < total_pages - 1:
            nav_row.append(btn("Next ➡️", f"emo:edit:{page + 1}", style="primary"))
        if nav_row:
            kb.append(nav_row)

        kb.append([
            btn("♻️ Reset Defaults", "emo:reset_defaults", style="danger"),
            btn("🔙 Emojis Menu", "emo:menu", style="primary"),
        ])
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            f"<b>Edit Bot Emojis (Page {page + 1}/{total_pages})</b>\n"
            f"Total Editable Locations: <b>{len(items)}</b>\n\n"
            "Kisi bhi slot pe tap karke apna <b>Premium Custom Emoji</b>, <b>Custom Emoji Sticker</b>, ya <b>normal emoji</b> bhejein!\n"
            "(💎 = Premium custom emoji active)",
            buttons=kb,
        )

    async def show_intro_emoji_menu(self, chat_id: int, msg_id: int) -> None:
        e = self.ctx.emojis
        cur_disp = "(Sticker Set)" if e.intro_sticker_id else (e.intro_emoji_html or "Not set")
        status_lbl = "Intro Emoji: ON" if e.intro_enabled else "Intro Emoji: OFF"
        kb = [
            [btn(status_lbl, "emo:intro_toggle", style="success" if e.intro_enabled else "danger")],
            [btn("🔙 Emojis Menu", "emo:menu", style="primary")],
        ]
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            f"<b>{e.render_html('rocket')} /start Intro Emoji Editor</b>\n\n"
            f"• Current: {cur_disp}\n"
            "• Effect: <code>/start</code> karne par pehle yeh single emoji/sticker dikhega, ~2s baad delete hoga, phir dashboard animate hoke khulega!\n\n"
            "Naya <b>Single Emoji</b>, <b>Telegram Premium Custom Emoji</b>, ya <b>Sticker</b> abhi bhejein:",
            buttons=kb,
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

        if not await self.ctx.is_allowed(user_id, "any"):
            await self.ctx.bot.send_message(chat_id, "⛔ Ye admin-only bot hai.")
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
        if state == "set_global_dm":
            await self.ctx.db.set_setting("global_dm_reply", text[:600])
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_message(
                chat_id, "✅ Global DM Auto-Reply update ho gaya!", buttons=[[btn("🏠 Dashboard", "dash:home", style="success")]]
            )
        elif state == "set_log_channel":
            fwd_chat = (message.get("forward_origin") or {}).get("chat") or message.get("forward_from_chat")
            ch_id = None
            if fwd_chat and fwd_chat.get("id"):
                ch_id = int(fwd_chat["id"])
            elif text.lstrip("-").isdigit():
                ch_id = int(text)
            if not ch_id:
                await self.ctx.bot.send_message(chat_id, "❌ Log channel se message forward karein ya numeric channel ID bhejein.")
                return
            await self.ctx.db.set_setting("log_channel_id", str(ch_id))
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_message(
                chat_id, f"✅ Log channel set: <code>{ch_id}</code>", buttons=[[btn("🏠 Dashboard", "dash:home", style="success")]]
            )
        elif state == "set_backup_restore":
            doc = message.get("document")
            if not doc:
                await self.ctx.bot.send_message(chat_id, "⚠️ <code>bot_backup_state.json</code> file upload karein.")
                return
            with tempfile.TemporaryDirectory() as tmpdir:
                dest = Path(tmpdir) / "restore.json"
                await self.ctx.bot.download_file(doc["file_id"], str(dest))
                snapshot = json.loads(dest.read_text(encoding="utf-8"))
            counts = await self.ctx.db.import_snapshot(snapshot)
            self.ctx.clear_state(user_id)
            await self.ctx.accounts.start_all()
            await self.ctx.bot.send_message(
                chat_id,
                f"✅ <b>Backup Restored!</b>\nAccounts: {counts['accounts']} | Groups: {counts['group_configs']} | Settings: {counts['settings']}",
                buttons=[[btn("🏠 Dashboard", "dash:home", style="success")]],
            )
        elif state == "adm_add_id":
            if not text.isdigit():
                await self.ctx.bot.send_message(chat_id, "❌ Valid numeric Telegram User ID bhejein.")
                return
            uid = int(text)
            await self.ctx.db.upsert_sub_admin(uid, f"Admin {uid}", ["accounts", "tagger", "personas"])
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_message(
                chat_id, f"✅ Sub-admin <code>{uid}</code> added!", buttons=[[btn("👑 Manage Sub-Admins", "adm:list", style="success")]]
            )
        elif state == "emo_import_pack":
            short_name = extract_pack_short_name(text)
            if not short_name:
                await self.ctx.bot.send_message(chat_id, "❌ Valid pack link bhejein (e.g. <code>https://t.me/addemoji/PackName</code>) ya short name.")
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
                await self.ctx.bot.send_message(
                    chat_id,
                    f"✅ Pack <b>{html.escape(short_name)}</b> se <b>{stats['added']}</b> custom emojis save hue!\n"
                    f"🎯 <b>{stats['matched_slots']}</b> UI slots exact meaning ke hisaab se auto-bind hue (zero random emojis!).\n"
                    "<i>Baaki slots apni clean default emoji pe hain — chaho to 'Bind Exact Slot' se manually set kar lo.</i>",
                    buttons=[[btn("📌 Bind Exact Slot", "emo:slots", style="success"), btn("✨ Emojis Menu", "emo:menu")]],
                )
            except Exception as exc:
                await self.ctx.bot.send_message(
                    chat_id, f"❌ Pack fetch error: <code>{html.escape(str(exc))}</code>", buttons=back_home_kb("emo:menu")
                )
        elif state == "emo_import_msg":
            pairs = extract_custom_emojis_from_message(message)
            if not pairs:
                await self.ctx.bot.send_message(chat_id, "⚠️ Is message me koi Telegram Premium custom emoji nahi mila.")
                return
            stats = self.ctx.emojis.add_pairs(pairs)
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_message(
                chat_id,
                f"✅ <b>{stats['added']}</b> custom emojis saved, <b>{stats['matched_slots']}</b> meaning-matched slots updated!",
                buttons=[[btn("📌 Bind Exact Slot", "emo:slots", style="success"), btn("✨ Emojis Menu", "emo:menu")]],
            )
        elif state.startswith("emo_bind:"):
            parts = state.split(":")
            slot = parts[1]
            page_s = parts[2] if len(parts) > 2 else "0"
            if text.upper() == "CLEAR":
                self.ctx.emojis.clear_slot(slot)
                await self.ctx.emojis.save()
                self.ctx.clear_state(user_id)
                await self.ctx.bot.send_message(
                    chat_id,
                    f"✅ Slot <b>{html.escape(SLOT_LABELS.get(slot, slot))}</b> default pe reset ho gaya.",
                    buttons=[[btn("🔙 Emoji List", f"emo:edit:{page_s}", style="primary")]],
                )
                return
            pairs = extract_custom_emojis_from_message(message)
            if pairs:
                fb, eid = pairs[0]
                self.ctx.emojis.set_slot(slot, eid, base_emoji=fb)
            elif text:
                self.ctx.emojis.set_slot_unicode(slot, text)
            else:
                await self.ctx.bot.send_message(
                    chat_id,
                    "⚠️ Ek Telegram Premium custom emoji, custom-emoji sticker, ya normal emoji bhejein (ya <code>CLEAR</code> likhein).",
                )
                return
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            rendered = self.ctx.emojis.render_html(slot)
            await self.ctx.bot.send_message(
                chat_id,
                f"✅ Slot <b>{html.escape(SLOT_LABELS.get(slot, slot))}</b> updated to {rendered}!",
                buttons=[[btn("🔙 Emoji List", f"emo:edit:{page_s}", style="success"), btn("🏠 Dashboard", "dash:home")]],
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
                await self.ctx.bot.send_message(chat_id, "⚠️ Valid emoji, Premium custom emoji, ya sticker bhejein!")
                return
            self.ctx.emojis.intro_enabled = True
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_message(
                chat_id,
                "✅ <b>/start Intro Emoji</b> saved &amp; enabled!",
                buttons=[[btn("✨ Emojis Menu", "emo:menu", style="success"), btn("🏠 Dashboard", "dash:home")]],
            )
        elif state in {"emo_set_welcome", "emo_set_done"}:
            stk = message.get("sticker")
            if not stk or not stk.get("file_id"):
                await self.ctx.bot.send_message(chat_id, "⚠️ Koi bhi Telegram sticker send/forward karein!")
                return
            if state == "emo_set_welcome":
                self.ctx.emojis.welcome_sticker_id = str(stk["file_id"])
                lbl = "Welcome Sticker"
            else:
                self.ctx.emojis.done_sticker_id = str(stk["file_id"])
                lbl = "Tag-Done Sticker"
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_message(
                chat_id,
                f"✅ <b>{lbl}</b> set ho gaya!",
                buttons=[[btn("✨ Open Emojis Menu", "emo:menu", style="success")]],
            )

    async def _handle_callback(self, cb: Dict[str, Any]) -> None:
        cb_id = str(cb["id"])
        user_id = int((cb.get("from") or {}).get("id", 0))
        msg = cb.get("message") or {}
        chat_id = int((msg.get("chat") or {}).get("id", 0))
        msg_id = int(msg.get("message_id", 0))
        data = str(cb.get("data") or "")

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
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                f"<b>Global Default DM Auto-Reply</b>\n\nCurrent:\n<i>{html.escape(curr or '')}</i>\n\nNaya global message bhejein:",
                buttons=back_home_kb(),
            )
        elif data == "set:backup_menu":
            if not await self.ctx.is_allowed(user_id, "backup"):
                await self.ctx.bot.answer_callback(cb_id, "Permission denied", show_alert=True)
                return
            ch = await self.ctx.backup.get_log_channel()
            interval = await self.ctx.db.get_setting("backup_interval_mins", "0")
            kb = [
                [btn("📤 Send Dual Backup Now", "set:backup_now", style="success"), btn("♻️ Restore JSON", "set:backup_restore")],
                [btn("⏱ Auto: OFF", "set:bkp_int:0", style="danger"), btn("60m", "set:bkp_int:60"), btn("6h", "set:bkp_int:360")],
                [btn("🛠️ Set Log Channel", "set:log_ch"), btn("🏠 Dashboard", "dash:home")],
            ]
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                f"<b>Backup & Log Channel</b>\n\n• Log Channel: <code>{ch or 'Not set'}</code>\n• Auto-Backup: <b>{interval} mins</b>",
                buttons=kb,
            )
        elif data == "set:backup_now":
            await self.ctx.bot.answer_callback(cb_id, "Sending backup...")
            target = await self.ctx.backup.get_log_channel() or chat_id
            await self.ctx.backup.send_dual_backup(target, prefix="Manual Dual Backup")
        elif data.startswith("set:bkp_int:"):
            mins = data.split(":")[2]
            await self.ctx.db.set_setting("backup_interval_mins", mins)
            await self.ctx.bot.answer_callback(cb_id, f"Auto-backup set to {mins}m")
        elif data == "set:log_ch":
            self.ctx.states[user_id] = "set_log_channel"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                "Log channel se koi ek message forward karein (ya channel ID bhejein):",
                buttons=back_home_kb("set:backup_menu"),
            )
        elif data == "set:backup_restore":
            self.ctx.states[user_id] = "set_backup_restore"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                "<code>bot_backup_state.json</code> file yahan upload karein:",
                buttons=back_home_kb("set:backup_menu"),
            )
        elif data == "adm:list":
            if not await self.ctx.is_allowed(user_id, "admins"):
                await self.ctx.bot.answer_callback(cb_id, "Permission denied", show_alert=True)
                return
            admins = await self.ctx.db.list_sub_admins()
            kb = [[btn(f"👤 {a['user_id']} ({len(a['permissions'])} perms)", f"adm:edit:{a['user_id']}")] for a in admins]
            kb.append([btn("➕ Add Sub-Admin", "adm:add", style="success"), btn("🏠 Dashboard", "dash:home")])
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id, msg_id, f"<b>Sub-Admins ({len(admins)})</b>\nTap to toggle permissions:", buttons=kb
            )
        elif data == "adm:add":
            self.ctx.states[user_id] = "adm_add_id"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(chat_id, msg_id, "Naye Sub-Admin ka numeric User ID bhejein:", buttons=back_home_kb("adm:list"))
        elif data.startswith("adm:edit:"):
            target_uid = int(data.split(":")[2])
            perms = set(await self.ctx.db.get_sub_admin_perms(target_uid) or [])
            kb = [
                [btn(f"{'✅' if code in perms else '❌'} {label}", f"adm:tgl:{target_uid}:{code}", style="success" if code in perms else "primary")]
                for code, label in ADMIN_PERMISSIONS
            ]
            kb.append([btn("🗑 Remove Sub-Admin", f"adm:del:{target_uid}", style="danger")])
            kb.append([btn("🔙 Sub-Admins", "adm:list")])
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(chat_id, msg_id, f"<b>Permissions for {target_uid}</b>", buttons=kb)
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
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                "<b>Import Custom Emoji Pack</b>\n\nKoi bhi Telegram emoji pack link bhejein (e.g. <code>https://t.me/addemoji/PackName</code>):",
                buttons=back_home_kb("emo:menu"),
            )
        elif data == "emo:import_msg":
            self.ctx.states[user_id] = "emo_import_msg"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                "<b>Send Custom Emojis</b>\n\nEk hi message me apne favorite Telegram Premium custom emojis bhej dein—bot unke real IDs auto-extract karke buttons &amp; rich messages me laga dega!",
                buttons=back_home_kb("emo:menu"),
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
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                f"<b>Edit Emoji: {html.escape(slot.upper())}</b>\n"
                f"📍 {html.escape(SLOT_LABELS.get(slot, slot))}\n"
                f"🔹 Current: {cur}\n\n"
                "Naya <b>Premium Custom Emoji</b>, <b>Custom Emoji Sticker</b>, ya <b>normal emoji</b> bhejein!\n"
                "<i>(Default Unicode pe wapas jaane ke liye <code>CLEAR</code> likhein.)</i>",
                buttons=back_home_kb(f"emo:edit:{page_s}"),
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
            await self.ctx.bot.edit_message(
                chat_id, msg_id, "🎉 Koi bhi Premium/animated sticker bhejein jo <b>/start</b> pe dikhe:", buttons=back_home_kb("emo:menu")
            )
        elif data == "emo:set_done":
            self.ctx.states[user_id] = "emo_set_done"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id, msg_id, "🚀 Koi bhi Premium/animated sticker bhejein jo <b>Tagging Complete</b> hone pe bheja jaye:", buttons=back_home_kb("emo:menu")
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
