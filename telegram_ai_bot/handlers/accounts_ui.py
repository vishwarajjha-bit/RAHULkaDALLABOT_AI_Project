"""Account management UI: Phone -> Numpad OTP -> 2FA login, personas, group AI modes, DM auto-reply."""

from __future__ import annotations

import html
from typing import Any, Dict, List

from config.constants import AI_MODES
from services.bot_api import (
    build_inline_button as btn,
    rich_divider,
    rich_heading,
    rich_paragraph,
    rich_quote,
    rich_table,
)
from .context import AppContext
from .keyboards import back_home_kb, format_numpad_display, numpad_kb


class AccountsUI:
    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx

    async def show_accounts_list(self, chat_id: int, message_id: int | None = None) -> None:
        accounts = await self.ctx.db.list_accounts()
        rows = [
            [
                f"#{a['id']} {a['display_name'][:18]}",
                a.get("status", "ready"),
                "ON" if a.get("is_active") else "OFF",
            ]
            for a in accounts
        ]
        blocks = [
            rich_heading("Managed Telegram Accounts", level=2),
            rich_paragraph(
                "Har account ka bio me 'AI controlled account' rakhna recommended hai. "
                "Neeche se account select karke persona, groups aur DM reply manage karein."
            ),
            rich_divider(),
        ]
        if rows:
            blocks.append(rich_table(["Account", "Status", "Active"], rows))
        else:
            blocks.append(rich_quote("Abhi koi account login nahi hai. 'Add Account' se shuru karein."))

        kb: List[List[Dict[str, Any]]] = []
        for a in accounts[:20]:
            label = f"{'🟢' if a.get('status') == 'online' else '⚪'} #{a['id']} {a['display_name'][:22]}"
            kb.append([btn(label, f"acc:view:{a['id']}", style="primary")])
        kb.append([btn("➕ Add New Account", "acc:add", style="success"), btn("🏠 Dashboard", "dash:home")])

        if message_id:
            await self.ctx.bot.edit_message(chat_id, message_id, self._html_accounts(accounts), buttons=kb)
        else:
            await self.ctx.bot.send_rich_message(chat_id, blocks, buttons=kb)

    @staticmethod
    def _html_accounts(accounts: List[Dict[str, Any]]) -> str:
        if not accounts:
            return "<b>Managed Telegram Accounts</b>\n\nAbhi koi account login nahi hai."
        lines = ["<b>Managed Telegram Accounts</b>", ""]
        for a in accounts:
            lines.append(
                f"• <b>#{a['id']} {html.escape(str(a['display_name']))}</b> — "
                f"<code>{html.escape(str(a.get('status', 'ready')))}</code>"
            )
        return "\n".join(lines)

    async def show_account_detail(self, chat_id: int, message_id: int, account_id: int) -> None:
        acc = await self.ctx.db.get_account(account_id)
        if not acc:
            await self.ctx.bot.edit_message(chat_id, message_id, "Account nahi mila.", buttons=back_home_kb("acc:list"))
            return
        groups = await self.ctx.db.list_group_configs(account_id)
        active = bool(acc.get("is_active"))
        dm_on = bool(acc.get("dm_enabled"))
        dm_preview = (acc.get("dm_custom_reply") or "").strip() or "(Global Default)"
        text = (
            f"<b>Account #{acc['id']}: {html.escape(str(acc['display_name']))}</b>\n"
            f"Phone: <code>{html.escape(str(acc['phone_masked']))}</code> | Status: <code>{acc['status']}</code>\n"
            f"Groups Assigned: <b>{len(groups)}</b> | Emoji Level: <b>{acc.get('emoji_level', 'medium')}</b>\n"
            f"DM Auto-Reply: <b>{'ON' if dm_on else 'OFF'}</b> ({acc.get('dm_cooldown_hours', 12)}h cooldown)\n"
            f"DM Text: <i>{html.escape(dm_preview[:90])}</i>\n\n"
            f"<b>Persona:</b>\n{html.escape(str(acc.get('persona', ''))[:260])}"
        )
        kb = [
            [
                btn("✏️ Edit Persona", f"acc:persona:{account_id}"),
                btn(f"Emoji: {acc.get('emoji_level', 'medium').upper()}", f"acc:emoji:{account_id}"),
            ],
            [
                btn("📂 Manage Groups", f"acc:groups:{account_id}", style="primary"),
                btn("💬 Custom DM Reply", f"acc:dm_text:{account_id}"),
            ],
            [
                btn(f"DM Reply: {'ON' if dm_on else 'OFF'}", f"acc:dm_toggle:{account_id}", style="success" if dm_on else "danger"),
                btn("⏸ Pause" if active else "🟢 Activate", f"acc:toggle:{account_id}", style="danger" if active else "success"),
            ],
            [
                btn("🚀 Tag/Revive with This ID", f"tag:acc:{account_id}", style="success"),
                btn("🗑 Logout & Remove", f"acc:delete:{account_id}", style="danger"),
            ],
            [btn("🔙 Accounts", "acc:list"), btn("🏠 Dashboard", "dash:home")],
        ]
        await self.ctx.bot.edit_message(chat_id, message_id, text, buttons=kb)

    async def show_account_groups(self, chat_id: int, message_id: int, account_id: int, refresh: bool = False) -> None:
        await self.ctx.bot.edit_message(chat_id, message_id, "⏳ Groups load ho rahe hain...")
        try:
            cached = await self.ctx.tagger.scan_groups(
                account_id,
                force_refresh=refresh,
                on_progress=lambda m: self.ctx.bot.edit_message(chat_id, message_id, f"<code>{html.escape(m)}</code>"),
            )
        except Exception as exc:
            await self.ctx.bot.edit_message(
                chat_id, message_id, f"❌ Error: {html.escape(str(exc))}", buttons=back_home_kb(f"acc:view:{account_id}")
            )
            return

        assigned = {int(g["group_id"]): g for g in await self.ctx.db.list_group_configs(account_id)}
        kb: List[List[Dict[str, Any]]] = []
        for g in cached[:18]:
            gid = int(g["group_id"])
            cfg = assigned.get(gid)
            if cfg and cfg.get("enabled"):
                mode_tag = "REPLY" if cfg["ai_mode"] == "reply_only" else ("CHAT" if cfg["ai_mode"] == "active" else "OFF")
                label = f"🟢 [{mode_tag}] {g['title'][:24]}"
                style = "success" if mode_tag != "OFF" else "primary"
            else:
                label = f"➕ {g['title'][:28]}"
                style = "primary"
            kb.append([btn(label, f"acc:grpmode:{account_id}:{gid}", style=style)])
        kb.append([btn("🔄 Refresh Groups", f"acc:grpref:{account_id}"), btn("🔙 Account", f"acc:view:{account_id}")])
        text = (
            f"<b>Assign Groups — Account #{account_id}</b>\n"
            f"Total scanned: <b>{len(cached)}</b>\n\n"
            "Kisi group pe click karke AI Mode cycle karein:\n"
            "• <b>REPLY</b>: Sirf reply/mention pe chulbula Hinglish jawab\n"
            "• <b>CHAT</b>: Ongoing topic pe active baat-cheet\n"
            "• <b>OFF</b>: Disabled"
        )
        await self.ctx.bot.edit_message(chat_id, message_id, text, buttons=kb)

    # --- Callback Routing ---
    async def handle_callback(self, cb_id: str, user_id: int, chat_id: int, msg_id: int, data: str) -> bool:
        if not data.startswith(("acc:", "otp:")):
            return False

        if data.startswith("otp:"):
            await self._handle_otp_pad(cb_id, user_id, chat_id, msg_id, data.split(":")[1])
            return True

        parts = data.split(":")
        action = parts[1]

        if action == "list":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_accounts_list(chat_id, msg_id)
            return True

        if action == "add":
            if not await self.ctx.is_allowed(user_id, "accounts"):
                await self.ctx.bot.answer_callback(cb_id, "Permission denied", show_alert=True)
                return True
            self.ctx.states[user_id] = "acc_waiting_phone"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                "<b>Add Telegram Account (Step 1/3)</b>\n\n"
                "Apna phone number country code ke saath bhejein (jaise <code>+919876543210</code>).\n"
                "<i>Tip: Login ke baad OTP/2FA messages turant auto-delete honge aur 2FA password kahin save nahi hoga.</i>",
                buttons=back_home_kb("acc:list"),
            )
            return True

        account_id = int(parts[2])
        if action == "view":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_account_detail(chat_id, msg_id, account_id)
        elif action == "persona":
            self.ctx.states[user_id] = f"acc_persona:{account_id}"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                f"<b>Edit Persona — Account #{account_id}</b>\n\n"
                "Naya character/vibe description bhejein (Hinglish me, 1-3 lines me).\n"
                "Example: <i>Thoda naughty, chai-lover, witty gamer jo chhote mazedaar replies deta hai.</i>",
                buttons=back_home_kb(f"acc:view:{account_id}"),
            )
        elif action == "emoji":
            acc = await self.ctx.db.get_account(account_id)
            order = ["low", "medium", "high"]
            curr = (acc or {}).get("emoji_level", "medium")
            nxt = order[(order.index(curr) + 1) % len(order)] if curr in order else "medium"
            await self.ctx.db.update_account(account_id, emoji_level=nxt)
            await self.ctx.bot.answer_callback(cb_id, f"Emoji level: {nxt.upper()}")
            await self.show_account_detail(chat_id, msg_id, account_id)
        elif action == "dm_text":
            self.ctx.states[user_id] = f"acc_dm:{account_id}"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                f"<b>Custom DM Auto-Reply — Account #{account_id}</b>\n\n"
                "Message bhejein jo kisi ke DM karne par automatic jayega.\n"
                "<i>(Global default wapas use karne ke liye <code>CLEAR</code> bhejein.)</i>",
                buttons=back_home_kb(f"acc:view:{account_id}"),
            )
        elif action == "dm_toggle":
            acc = await self.ctx.db.get_account(account_id)
            nxt = 0 if (acc or {}).get("dm_enabled") else 1
            await self.ctx.db.update_account(account_id, dm_enabled=nxt)
            await self.ctx.bot.answer_callback(cb_id, f"DM Auto-Reply: {'ON' if nxt else 'OFF'}")
            await self.show_account_detail(chat_id, msg_id, account_id)
        elif action == "toggle":
            acc = await self.ctx.db.get_account(account_id)
            nxt = 0 if (acc or {}).get("is_active") else 1
            await self.ctx.db.update_account(account_id, is_active=nxt)
            if nxt:
                await self.ctx.accounts.start_account(account_id)
            else:
                await self.ctx.accounts.stop_account(account_id)
            await self.ctx.bot.answer_callback(cb_id, "Account Activated" if nxt else "Account Paused")
            await self.show_account_detail(chat_id, msg_id, account_id)
        elif action == "delete":
            await self.ctx.accounts.stop_account(account_id)
            await self.ctx.db.delete_account(account_id)
            await self.ctx.backup.log("#ACCOUNT_REMOVED", user_id, f"Deleted account #{account_id}")
            await self.ctx.bot.answer_callback(cb_id, "Account removed", show_alert=True)
            await self.show_accounts_list(chat_id, msg_id)
        elif action == "groups":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_account_groups(chat_id, msg_id, account_id, refresh=False)
        elif action == "grpref":
            await self.ctx.bot.answer_callback(cb_id, "Refreshing groups...")
            await self.show_account_groups(chat_id, msg_id, account_id, refresh=True)
        elif action == "grpmode":
            gid = int(parts[3])
            cached = await self.ctx.db.get_group_cache(account_id)
            meta = next((g for g in cached if int(g["group_id"]) == gid), {})
            existing = await self.ctx.db.get_group_config(account_id, gid)
            cycle = ["reply_only", "active", "paused"]
            if not existing:
                next_mode = "reply_only"
            else:
                curr = str(existing.get("ai_mode", "paused"))
                next_mode = cycle[(cycle.index(curr) + 1) % len(cycle)] if curr in cycle else "reply_only"
            await self.ctx.db.upsert_group_config(
                account_id=account_id,
                group_id=gid,
                group_title=str(meta.get("title", f"Group {gid}")),
                access_hash=int(meta.get("access_hash", 0)),
                ai_mode=next_mode,
                enabled=0 if next_mode == "paused" else 1,
            )
            await self.ctx.bot.answer_callback(cb_id, f"Mode: {AI_MODES[next_mode]}")
            await self.show_account_groups(chat_id, msg_id, account_id, refresh=False)
        return True

    async def _handle_otp_pad(self, cb_id: str, user_id: int, chat_id: int, msg_id: int, key: str) -> None:
        pending = self.ctx.accounts.pending_logins.get(user_id)
        if not pending:
            await self.ctx.bot.answer_callback(cb_id, "Login expired. Start again.", show_alert=True)
            return
        if key == "clear":
            pending.otp_buffer = ""
        elif key == "submit":
            if len(pending.otp_buffer) < 4:
                await self.ctx.bot.answer_callback(cb_id, "Poora OTP daalo!", show_alert=True)
                return
            await self.ctx.bot.answer_callback(cb_id, "Verifying OTP...")
            try:
                status, acc_id = await self.ctx.accounts.submit_otp(user_id, pending.otp_buffer)
            except Exception as exc:
                pending.otp_buffer = ""
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    f"❌ OTP Error: <code>{html.escape(str(exc))}</code>\nDobara try karein:",
                    buttons=numpad_kb("otp", "acc:list"),
                )
                return
            if status == "needs_2fa":
                self.ctx.states[user_id] = "acc_waiting_2fa"
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    "<b>2-Step Verification Password (Step 3/3)</b>\n\n"
                    "Apna 2FA password type karke bhejein.\n"
                    "<i>Message verify hote hi turant delete ho jayega aur password save nahi hoga.</i>",
                    buttons=back_home_kb("acc:list"),
                )
            else:
                self.ctx.clear_state(user_id)
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    f"✅ <b>Account #{acc_id} Login Successful!</b>\n"
                    "Bio me <code>AI controlled account</code> likhna mat bhoolna.",
                    buttons=[[btn("⚙️ Configure Account", f"acc:view:{acc_id}", style="success")], [btn("🏠 Dashboard", "dash:home")]],
                )
            return
        else:
            if len(pending.otp_buffer) < 8:
                pending.otp_buffer += key
        await self.ctx.bot.answer_callback(cb_id)
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            "<b>Enter Login OTP (Step 2/3 — Virtual Numpad)</b>\n\n"
            f"OTP: <code>{format_numpad_display(pending.otp_buffer)}</code>",
            buttons=numpad_kb("otp", "acc:list"),
        )

    # --- Text Input Routing ---
    async def handle_text(self, user_id: int, chat_id: int, msg_id: int, text: str) -> bool:
        state = self.ctx.states.get(user_id, "")
        if state == "acc_waiting_phone":
            await self.ctx.bot.delete_message(chat_id, msg_id)
            status = await self.ctx.bot.send_message(chat_id, "⏳ OTP request bheji ja rahi hai...")
            try:
                await self.ctx.accounts.begin_login(user_id, text)
            except Exception as exc:
                self.ctx.clear_state(user_id)
                await self.ctx.bot.edit_message(
                    chat_id,
                    int(status["message_id"]),
                    f"❌ Phone Login Error: <code>{html.escape(str(exc))}</code>",
                    buttons=back_home_kb("acc:list"),
                )
                return True
            self.ctx.states[user_id] = "acc_waiting_otp"
            await self.ctx.bot.edit_message(
                chat_id,
                int(status["message_id"]),
                "<b>Enter Login OTP (Step 2/3 — Virtual Numpad)</b>\n\n"
                f"OTP: <code>{format_numpad_display('')}</code>",
                buttons=numpad_kb("otp", "acc:list"),
            )
            return True

        if state == "acc_waiting_otp":
            await self.ctx.bot.delete_message(chat_id, msg_id)
            await self.ctx.bot.send_message(chat_id, "⚠️ Security ke liye upar wale Virtual Numpad buttons use karein.")
            return True

        if state == "acc_waiting_2fa":
            # Immediately delete 2FA password message from Telegram chat!
            await self.ctx.bot.delete_message(chat_id, msg_id)
            status = await self.ctx.bot.send_message(chat_id, "🔐 2FA verify ho raha hai...")
            try:
                acc_id = await self.ctx.accounts.submit_2fa_password(user_id, text)
            except Exception as exc:
                await self.ctx.bot.edit_message(
                    chat_id,
                    int(status["message_id"]),
                    f"❌ 2FA Error: <code>{html.escape(str(exc))}</code>\nSahi password dobara bhejein:",
                    buttons=back_home_kb("acc:list"),
                )
                return True
            self.ctx.clear_state(user_id)
            await self.ctx.bot.edit_message(
                chat_id,
                int(status["message_id"]),
                f"✅ <b>Account #{acc_id} Login Successful!</b>\n"
                "<i>(Aapka 2FA password message delete kar diya gaya aur save nahi kiya gaya.)</i>",
                buttons=[[btn("⚙️ Configure Account", f"acc:view:{acc_id}", style="success")], [btn("🏠 Dashboard", "dash:home")]],
            )
            return True

        if state.startswith("acc_persona:"):
            account_id = int(state.split(":")[1])
            await self.ctx.db.update_account(account_id, persona=text.strip()[:800])
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_message(
                chat_id,
                f"✅ Account #{account_id} ka persona update ho gaya!",
                buttons=[[btn("⚙️ Open Account", f"acc:view:{account_id}", style="success")]],
            )
            return True

        if state.startswith("acc_dm:"):
            account_id = int(state.split(":")[1])
            val = "" if text.strip().upper() == "CLEAR" else text.strip()[:600]
            await self.ctx.db.update_account(account_id, dm_custom_reply=val)
            self.ctx.clear_state(user_id)
            note = "Global default DM reply active." if not val else "Custom DM reply saved!"
            await self.ctx.bot.send_message(
                chat_id,
                f"✅ {note}",
                buttons=[[btn("⚙️ Open Account", f"acc:view:{account_id}", style="success")]],
            )
            return True

        return False
