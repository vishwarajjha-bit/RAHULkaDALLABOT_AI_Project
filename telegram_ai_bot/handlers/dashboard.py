"""Main Bot API update router: /start streaming dashboard, settings, backup/restore, sub-admins."""

from __future__ import annotations

import html
import json
import tempfile
from pathlib import Path
from typing import Any, Dict, List

from config.constants import ADMIN_PERMISSIONS
from services.bot_api import build_inline_button as btn, build_rich_dashboard
from services.emoji_pack import (
    SLOT_LABELS,
    extract_custom_emojis_from_message,
    extract_pack_short_name,
)
from .accounts_ui import AccountsUI
from .context import AppContext
from .keyboards import back_home_kb, icon_btn, main_dashboard_kb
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
        title_plain = f"{e.get_unicode('brand')} AI Group Controller {e.get_unicode('spark')}"
        title_html = f"{e.render_html('brand')} AI Group Controller {e.render_html('spark')}"
        sub_plain = f"{e.get_unicode('bolt')} Multi-account Hinglish persona manager with APInex AI & Group Revival Tagger."
        sub_html = f"{e.render_html('bolt')} Multi-account Hinglish persona manager with APInex AI &amp; Group Revival Tagger."
        note_plain = f"{e.get_unicode('admin')} Har managed account ke bio me 'AI controlled account' rakhein. Secrets sirf .env me safe hain."
        note_html = f"{e.render_html('admin')} Har managed account ke bio me 'AI controlled account' rakhein. Secrets sirf .env me safe hain."

        blocks = build_rich_dashboard(
            title=title_plain,
            subtitle=sub_plain,
            metrics=[
                (f"{e.get_unicode('accounts')} Accounts Online", f"{online_count} / {len(accounts)}"),
                (f"{e.get_unicode('chat')} Active AI Groups", f"{active_groups}"),
                (f"{e.get_unicode('schedule')} Pending Schedules", f"{len(schedules)}"),
                (f"{e.get_unicode('spark')} Premium Emojis", f"{emo_stats['pool_size']} ({emo_stats['bound_slots']}/{emo_stats['total_slots']} slots)"),
                (f"{e.get_unicode('fire')} APInex Model", self.ctx.settings.apinex_model),
                (f"{e.get_unicode('online') if not self.ctx.accounts.global_paused else e.get_unicode('pause')} Status", "Paused" if self.ctx.accounts.global_paused else "Active"),
            ],
            note=note_plain,
            title_html=title_html,
            subtitle_html=sub_html,
            note_html=note_html,
        )
        kb = main_dashboard_kb(self.ctx.accounts.global_paused, anim_on, emojis=e)
        return blocks, kb

    async def show_dashboard(self, chat_id: int, animate: bool = False) -> None:
        if animate and self.ctx.emojis.welcome_sticker_id:
            await self.ctx.bot.send_sticker(chat_id, self.ctx.emojis.welcome_sticker_id)
        blocks, kb = await self._build_dashboard()
        await self.ctx.bot.send_reveal_dashboard(chat_id, blocks, kb, animate=animate)

    async def show_emoji_menu(self, chat_id: int, msg_id: int | None = None) -> None:
        e = self.ctx.emojis
        s = e.summary()
        txt = (
            f"<b>{e.render_html('spark')} Premium Emojis &amp; Stickers Manager {e.render_html('gem')}</b>\n\n"
            f"• Imported Real Custom Emojis: <b>{s['pool_size']}</b>\n"
            f"• Decorated UI Slots: <b>{s['bound_slots']} / {s['total_slots']}</b>\n"
            f"• Welcome Sticker: <b>{'Set ✅' if s['welcome_sticker'] else 'Not set'}</b>\n"
            f"• Tag-Done Sticker: <b>{'Set ✅' if s['done_sticker'] else 'Not set'}</b>\n\n"
            "<i>Tip: Real custom emojis render karne ke liye Telegram Bot owner ke paas Premium/Fragment username hona chahiye; "
            "warna bot automatically vibrant standard emojis pe fallback kar deta hai!</i>"
        )
        kb = [
            [
                icon_btn("Import Emoji Pack", "emo:import_pack", "add", e, style="success"),
                icon_btn("Smart Match Msg", "emo:import_msg", "emoji", e, style="primary"),
            ],
            [
                icon_btn("Bind Exact Slot", "emo:slots", "pin", e, style="success"),
                icon_btn("Re-Match Smart", "emo:autofill", "spark", e, style="primary"),
            ],
            [
                icon_btn("Welcome Sticker", "emo:set_welcome", "fire", e, style="primary"),
                icon_btn("Tag-Done Sticker", "emo:set_done", "rocket", e, style="primary"),
            ],
            [
                icon_btn("Clear All", "emo:clear", "trash", e, style="danger"),
                btn("🏠 Dashboard", "dash:home", style="primary"),
            ],
        ]
        if msg_id:
            await self.ctx.bot.edit_message(chat_id, msg_id, txt, buttons=kb)
        else:
            await self.ctx.bot.send_message(chat_id, txt, buttons=kb)

    async def show_emoji_slots(self, chat_id: int, msg_id: int) -> None:
        e = self.ctx.emojis
        items = list(SLOT_LABELS.items())
        kb: List[List[Dict[str, Any]]] = []
        row: List[Dict[str, Any]] = []
        for slot, label in items:
            prefix = "💎 " if e.get_id(slot) else f"{e.get_unicode(slot)} "
            row.append(btn(f"{prefix}{label}", f"emo:bind:{slot}", style="success" if e.get_id(slot) else "primary"))
            if len(row) == 2:
                kb.append(row)
                row = []
        if row:
            kb.append(row)
        kb.append([btn("🔙 Emojis Menu", "emo:menu", style="primary")])
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            "<b>Bind Exact Custom Emoji per Button/Section</b>\n\n"
            "Kisi bhi button/slot pe click karke apna exact Premium custom emoji set karein. "
            "(💎 = Custom emoji bound; baaki slots apna clean default emoji rakhte hain — zero random emojis!)",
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
            slot = state.split(":", 1)[1]
            if text.upper() == "CLEAR":
                self.ctx.emojis.clear_slot(slot)
                await self.ctx.emojis.save()
                self.ctx.clear_state(user_id)
                await self.ctx.bot.send_message(
                    chat_id, f"✅ Slot <b>{html.escape(SLOT_LABELS.get(slot, slot))}</b> default pe reset ho gaya.", buttons=[[btn("📌 Slots", "emo:slots", style="primary")]]
                )
                return
            pairs = extract_custom_emojis_from_message(message)
            if not pairs:
                await self.ctx.bot.send_message(chat_id, "⚠️ Ek Telegram Premium custom emoji bhejein (ya <code>CLEAR</code> likhein).")
                return
            fb, eid = pairs[0]
            self.ctx.emojis.set_slot(slot, eid, base_emoji=fb)
            await self.ctx.emojis.save()
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_message(
                chat_id,
                f"✅ Slot <b>{html.escape(SLOT_LABELS.get(slot, slot))}</b> ab exactly us custom emoji se bind ho gaya!",
                buttons=[[btn("📌 More Slots", "emo:slots", style="success"), btn("🏠 Dashboard", "dash:home")]],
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
            await self.show_emoji_slots(chat_id, msg_id)
        elif data.startswith("emo:bind:"):
            slot = data.split(":", 2)[2]
            self.ctx.states[user_id] = f"emo_bind:{slot}"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                f"<b>Bind Slot: {html.escape(SLOT_LABELS.get(slot, slot))}</b>\n\n"
                "Ab sirf <b>ek</b> exact Telegram Premium custom emoji bhejein jo is button/section pe lagna chahiye.\n"
                "<i>(Default Unicode pe wapas jaane ke liye <code>CLEAR</code> bhejein.)</i>",
                buttons=back_home_kb("emo:slots"),
            )
        elif data == "emo:autofill":
            bound = self.ctx.emojis.match_pool_semantically()
            await self.ctx.emojis.save()
            await self.ctx.bot.answer_callback(cb_id, f"Semantically matched {bound} slots (no random emojis)!", show_alert=True)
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
