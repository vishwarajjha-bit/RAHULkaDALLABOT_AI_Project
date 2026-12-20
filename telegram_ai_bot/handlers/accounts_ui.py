"""Account management UI: Phone -> Numpad OTP -> 2FA login, personas, group AI modes, DM auto-reply."""

from __future__ import annotations

import html
from typing import Any, Dict, List

from config.constants import AI_MODES
from services.bot_api import (
    rich_table,
    to_sans_bold,
    to_small_caps,
)
from .context import AppContext
from .keyboards import back_home_kb, format_numpad_display, icon_btn, numpad_kb


class AccountsUI:
    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx

    async def show_accounts_list(self, chat_id: int, message_id: int | None = None) -> None:
        e = self.ctx.emojis
        accounts = await self.ctx.db.list_accounts()
        tbl = None
        if accounts:
            table_rows = []
            for a in accounts:
                st_slot = "online" if a.get("status") == "online" else "offline"
                st_val = str(a.get("status", "ready"))
                act_val = "ON" if a.get("is_active") else "OFF"
                table_rows.append((
                    (f"#{a['id']} {a['display_name'][:18]}", f"{e.render_html('accounts')} <b>#{a['id']}</b> {html.escape(str(a['display_name'][:18]))}"),
                    (f"{e.get_unicode(st_slot)} {st_val}", f"{e.render_html(st_slot)} {html.escape(st_val)}"),
                    (act_val, f"<b>{act_val}</b>"),
                ))
            tbl = rich_table(
                [to_small_caps("Account"), to_small_caps("Status"), to_small_caps("Active")],
                table_rows,
            )

        kb: List[List[Dict[str, Any]]] = []
        for a in accounts[:20]:
            slot = "online" if a.get("status") == "online" else "offline"
            kb.append([icon_btn(f"#{a['id']} {a['display_name'][:20]}", f"acc:view:{a['id']}", slot, e, style="primary")])
        kb.append([
            icon_btn("Add New Account", "acc:add", "add", e, style="success"),
            icon_btn("Dashboard", "dash:home", "home", e, style="primary"),
        ])

        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Managed Telegram Accounts",
            title_html=f"{e.render_html('accounts')} {to_sans_bold('Managed Telegram Accounts')}",
            body="Har account ka bio me 'AI controlled account' rakhna recommended hai. Neeche se account select karke manage karein.",
            table=tbl,
            quote="" if accounts else "Abhi koi account login nahi hai. 'Add New Account' se shuru karein.",
            quote_html="" if accounts else f"{e.render_html('spark')} <i>Abhi koi account login nahi hai. 'Add New Account' se shuru karein.</i>",
            rows=kb,
            replace_msg_id=message_id,
        )

    async def show_account_detail(self, chat_id: int, message_id: int, account_id: int) -> None:
        e = self.ctx.emojis
        acc = await self.ctx.db.get_account(account_id)
        if not acc:
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Not Found",
                title_html=f"{e.render_html('warn')} {to_sans_bold('Account Not Found')}",
                body="Account nahi mila.",
                rows=back_home_kb("acc:list", e),
                replace_msg_id=message_id,
            )
            return
        groups = await self.ctx.db.list_group_configs(account_id)
        active = bool(acc.get("is_active"))
        dm_on = bool(acc.get("dm_enabled"))
        st_slot = "online" if acc.get("status") == "online" else "offline"
        dm_preview = (acc.get("dm_custom_reply") or "").strip() or "(Global Default)"

        dm_cd_raw = acc.get("dm_cooldown_hours")
        dm_cd = 0 if dm_cd_raw is None else max(0, int(dm_cd_raw))
        cd_label = "Every DM" if dm_cd == 0 else f"{dm_cd}h"
        tbl = rich_table(
            headers=[to_small_caps("Field"), to_small_caps("Value")],
            rows=[
                ((f"{e.get_unicode('key')} {to_small_caps('Phone')}", f"{e.render_html('key')} {to_small_caps('Phone')}"), (str(acc["phone_masked"]), f"<code>{html.escape(str(acc['phone_masked']))}</code>")),
                ((f"{e.get_unicode(st_slot)} {to_small_caps('Status')}", f"{e.render_html(st_slot)} {to_small_caps('Status')}"), (str(acc["status"]), f"<b>{html.escape(str(acc['status']))}</b>")),
                ((f"{e.get_unicode('group')} {to_small_caps('Groups')}", f"{e.render_html('group')} {to_small_caps('Groups')}"), (f"{len(groups)} assigned", f"<b>{len(groups)}</b> assigned")),
                ((f"{e.get_unicode('emoji')} {to_small_caps('Emoji Level')}", f"{e.render_html('emoji')} {to_small_caps('Emoji Level')}"), (str(acc.get("emoji_level", "medium")).upper(), f"<b>{html.escape(str(acc.get('emoji_level', 'medium')).upper())}</b>")),
                ((f"{e.get_unicode('dm')} {to_small_caps('DM Auto-Reply')}", f"{e.render_html('dm')} {to_small_caps('DM Auto-Reply')}"), (f"{'ON' if dm_on else 'OFF'} ({cd_label})", f"<b>{'ON' if dm_on else 'OFF'}</b> ({cd_label})")),
            ],
        )
        kb = [
            [
                icon_btn("Edit Persona", f"acc:persona:{account_id}", "persona", e, style="primary"),
                icon_btn(f"Emoji: {acc.get('emoji_level', 'medium').upper()}", f"acc:emoji:{account_id}", "emoji", e, style="primary"),
            ],
            [
                icon_btn("Manage Groups", f"acc:groups:{account_id}", "group", e, style="primary"),
                icon_btn("Custom DM Reply", f"acc:dm_text:{account_id}", "dm", e, style="primary"),
            ],
            [
                icon_btn(f"DM Reply: {'ON' if dm_on else 'OFF'}", f"acc:dm_toggle:{account_id}", "online" if dm_on else "offline", e, style="success" if dm_on else "danger"),
                icon_btn(f"DM CD: {cd_label}", f"acc:dm_cd:{account_id}", "schedule", e, style="primary"),
            ],
            [
                icon_btn("Pause" if active else "Activate", f"acc:toggle:{account_id}", "pause" if active else "online", e, style="danger" if active else "success"),
                icon_btn("Tag/Revive Here", f"tag:acc:{account_id}", "rocket", e, style="success"),
            ],
            [
                icon_btn("Logout & Remove", f"acc:delete:{account_id}", "trash", e, style="danger"),
            ],
            [
                icon_btn("Accounts", "acc:list", "back", e, style="primary"),
                icon_btn("Dashboard", "dash:home", "home", e, style="primary"),
            ],
        ]
        acc_title = f"Account #{acc['id']}:"
        full_persona = str(acc.get("persona", "") or "")
        persona_preview = full_persona[:240] + ("..." if len(full_persona) > 240 else "")
        p_label = f"Persona ({len(full_persona)} chars):" if len(full_persona) > 240 else "Persona:"
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title=f"{acc_title} {acc['display_name']}",
            title_html=f"{e.render_html('accounts')} {to_sans_bold(acc_title)} {html.escape(str(acc['display_name']))}",
            table=tbl,
            body=f"DM Text: {dm_preview[:90]}",
            body_html=f"{e.render_html('dm')} <b>DM Text:</b> <i>{html.escape(dm_preview[:90])}</i>",
            quote=f"{p_label} {persona_preview}",
            quote_html=f"{e.render_html('persona')} <b>{p_label}</b> {html.escape(persona_preview)}",
            rows=kb,
            replace_msg_id=message_id,
        )

    async def show_account_groups(self, chat_id: int, message_id: int, account_id: int, refresh: bool = False) -> None:
        e = self.ctx.emojis
        status_msg = await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Loading Groups",
            title_html=f"{e.render_html('schedule')} {to_sans_bold('Loading Groups...')}",
            body="Groups fetch ho rahe hain...",
            replace_msg_id=message_id,
        )
        cur_msg_id = int(status_msg["message_id"])

        async def _prog(m: str) -> None:
            try:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Scanning Groups",
                    title_html=f"{e.render_html('schedule')} {to_sans_bold('Scanning Groups...')}",
                    body=m,
                    body_html=f"<code>{html.escape(m)}</code>",
                    replace_msg_id=cur_msg_id,
                    try_edit=True,
                )
            except Exception:
                pass

        try:
            cached = await self.ctx.tagger.scan_groups(
                account_id,
                force_refresh=refresh,
                on_progress=_prog,
            )
        except Exception as exc:
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Scan Error",
                title_html=f"{e.render_html('cancel')} {to_sans_bold('Scan Error')}",
                body=str(exc),
                body_html=f"<code>{html.escape(str(exc))}</code>",
                rows=back_home_kb(f"acc:view:{account_id}", e),
                replace_msg_id=cur_msg_id,
            )
            return

        assigned = {int(g["group_id"]): g for g in await self.ctx.db.list_group_configs(account_id)}
        kb: List[List[Dict[str, Any]]] = []
        for g in cached[:18]:
            gid = int(g["group_id"])
            cfg = assigned.get(gid)
            if cfg and cfg.get("enabled"):
                mode_tag = "REPLY" if cfg["ai_mode"] == "reply_only" else ("CHAT" if cfg["ai_mode"] == "active" else "OFF")
                label = f"[{mode_tag}] {g['title'][:22]}"
                slot = "online" if mode_tag != "OFF" else "pause"
                style = "success" if mode_tag != "OFF" else "primary"
            else:
                label = g["title"][:26]
                slot = "add"
                style = "primary"
            kb.append([icon_btn(label, f"acc:grpmode:{account_id}:{gid}", slot, e, style=style, premium_font=False)])
        kb.append([
            icon_btn("Refresh Groups", f"acc:grpref:{account_id}", "refresh", e, style="primary"),
            icon_btn("Back to Account", f"acc:view:{account_id}", "back", e, style="primary"),
        ])
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title=f"Assign Groups — #{account_id}",
            title_html=f"{e.render_html('group')} {to_sans_bold(f'Assign Groups — #{account_id}')}",
            body=f"Total scanned: {len(cached)}. Tap karke AI mode cycle karein (REPLY / CHAT / OFF).",
            body_html=(
                f"Total scanned: <b>{len(cached)}</b><br>"
                "Kisi group pe click karke AI Mode cycle karein:<br>"
                "• <b>REPLY</b>: Sirf reply/mention pe chulbula jawab<br>"
                "• <b>CHAT</b>: Ongoing topic pe active baat-cheet<br>"
                "• <b>OFF</b>: Disabled"
            ),
            rows=kb,
            replace_msg_id=cur_msg_id,
        )

    # --- Callback Routing ---
    async def handle_callback(self, cb_id: str, user_id: int, chat_id: int, msg_id: int, data: str) -> bool:
        if not data.startswith(("acc:", "otp:")):
            return False

        if data.startswith("otp:"):
            await self._handle_otp_pad(cb_id, user_id, chat_id, msg_id, data.split(":")[1])
            return True

        e = self.ctx.emojis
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
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Add Telegram Account (1/3)",
                title_html=f"{e.render_html('add')} {to_sans_bold('Add Telegram Account (1/3)')}",
                body="Apna phone number country code ke saath bhejein (jaise +919876543210).",
                body_html="Apna phone number country code ke saath bhejein (jaise <code>+919876543210</code>).",
                quote="Login ke baad OTP/2FA messages turant auto-delete honge aur 2FA password kahin save nahi hoga.",
                rows=back_home_kb("acc:list", e),
                replace_msg_id=msg_id,
            )
            return True

        account_id = int(parts[2])
        if action == "view":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_account_detail(chat_id, msg_id, account_id)
        elif action == "persona":
            self.ctx.states[user_id] = f"acc_persona:{account_id}"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title=f"Edit Persona — #{account_id}",
                title_html=f"{e.render_html('persona')} {to_sans_bold(f'Edit Persona — #{account_id}')}",
                body="Apne exact DO aur DON'T rules bhejein (NO length limit — jitna lamba chahe bhej sakte ho!). Bot aapke persona ko #1 priority dega.",
                quote="Example: Sweet Delhi ladki ho. Hamesha chhote reply do. Kabhi 'bhai' ya 'tu' mat bolo, 'aap/ji' bolo. Emojis bilkul mat lagao.",
                rows=back_home_kb(f"acc:view:{account_id}", e),
                replace_msg_id=msg_id,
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
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title=f"Custom DM Reply — #{account_id}",
                title_html=f"{e.render_html('dm')} {to_sans_bold(f'Custom DM Reply — #{account_id}')}",
                body="Message bhejein jo kisi ke DM karne par automatic jayega. (Optional: {name} likhne se samne wale ka naam aa jayega!)",
                quote="Global default wapas use karne ke liye CLEAR bhejein.",
                rows=back_home_kb(f"acc:view:{account_id}", e),
                replace_msg_id=msg_id,
            )
        elif action == "dm_toggle":
            acc = await self.ctx.db.get_account(account_id)
            nxt = 0 if (acc or {}).get("dm_enabled") else 1
            await self.ctx.db.update_account(account_id, dm_enabled=nxt)
            if nxt:
                self.ctx.accounts.clear_dm_cooldowns(account_id)
            await self.ctx.bot.answer_callback(cb_id, f"DM Auto-Reply: {'ON (CD reset)' if nxt else 'OFF'}")
            await self.show_account_detail(chat_id, msg_id, account_id)
        elif action == "dm_cd":
            acc = await self.ctx.db.get_account(account_id)
            order = [0, 1, 6, 12]
            raw_curr = (acc or {}).get("dm_cooldown_hours")
            curr = 0 if raw_curr is None else max(0, int(raw_curr))
            nxt = order[(order.index(curr) + 1) % len(order)] if curr in order else 0
            await self.ctx.db.update_account(account_id, dm_cooldown_hours=nxt)
            self.ctx.accounts.clear_dm_cooldowns(account_id)
            label = "Every DM" if nxt == 0 else f"{nxt}h"
            await self.ctx.bot.answer_callback(cb_id, f"DM Cooldown: {label} (reset!)")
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
        e = self.ctx.emojis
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
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="OTP Error",
                    title_html=f"{e.render_html('cancel')} {to_sans_bold('OTP Error')}",
                    body=f"{exc}\nDobara try karein:",
                    body_html=f"<code>{html.escape(str(exc))}</code><br>Dobara try karein:",
                    rows=numpad_kb("otp", "acc:list", e),
                    replace_msg_id=msg_id,
                )
                return
            if status == "needs_2fa":
                self.ctx.states[user_id] = "acc_waiting_2fa"
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="2-Step Verification (3/3)",
                    title_html=f"{e.render_html('key')} {to_sans_bold('2-Step Verification (3/3)')}",
                    body="Apna 2FA password type karke bhejein.",
                    quote="Message verify hote hi turant delete ho jayega aur password save nahi hoga.",
                    rows=back_home_kb("acc:list", e),
                    replace_msg_id=msg_id,
                )
            else:
                self.ctx.clear_state(user_id)
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title=f"Account #{acc_id} Logged In!",
                    title_html=f"{e.render_html('check')} {to_sans_bold(f'Account #{acc_id} Login Successful!')}",
                    body="Bio me 'AI controlled account' likhna mat bhoolna.",
                    body_html="Bio me <code>AI controlled account</code> likhna mat bhoolna.",
                    rows=[
                        [icon_btn("Configure Account", f"acc:view:{acc_id}", "accounts", e, style="success")],
                        [icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
                    ],
                    replace_msg_id=msg_id,
                )
            return
        else:
            if len(pending.otp_buffer) < 8:
                pending.otp_buffer += key
        await self.ctx.bot.answer_callback(cb_id)
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Enter Login OTP (2/3)",
            title_html=f"{e.render_html('key')} {to_sans_bold('Enter Login OTP (2/3 — Numpad)')}",
            body=f"OTP: {format_numpad_display(pending.otp_buffer)}",
            body_html=f"OTP: <code>{format_numpad_display(pending.otp_buffer)}</code>",
            rows=numpad_kb("otp", "acc:list", e),
            replace_msg_id=msg_id,
            try_edit=True,
        )

    # --- Text Input Routing ---
    async def handle_text(self, user_id: int, chat_id: int, msg_id: int, text: str) -> bool:
        e = self.ctx.emojis
        state = self.ctx.states.get(user_id, "")
        if state == "acc_waiting_phone":
            await self.ctx.bot.delete_message(chat_id, msg_id)
            status = await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Sending OTP Request",
                title_html=f"{e.render_html('schedule')} {to_sans_bold('Sending OTP Request...')}",
                body="Telegram OTP bheja ja raha hai...",
            )
            st_id = int(status["message_id"])
            try:
                await self.ctx.accounts.begin_login(user_id, text)
            except Exception as exc:
                self.ctx.clear_state(user_id)
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Phone Login Error",
                    title_html=f"{e.render_html('cancel')} {to_sans_bold('Phone Login Error')}",
                    body=str(exc),
                    body_html=f"<code>{html.escape(str(exc))}</code>",
                    rows=back_home_kb("acc:list", e),
                    replace_msg_id=st_id,
                )
                return True
            self.ctx.states[user_id] = "acc_waiting_otp"
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Enter Login OTP (2/3)",
                title_html=f"{e.render_html('key')} {to_sans_bold('Enter Login OTP (2/3 — Numpad)')}",
                body=f"OTP: {format_numpad_display('')}",
                body_html=f"OTP: <code>{format_numpad_display('')}</code>",
                rows=numpad_kb("otp", "acc:list", e),
                replace_msg_id=st_id,
            )
            return True

        if state == "acc_waiting_otp":
            await self.ctx.bot.delete_message(chat_id, msg_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Use Virtual Numpad",
                title_html=f"{e.render_html('warn')} {to_sans_bold('Use Virtual Numpad')}",
                body="Security ke liye upar wale Virtual Numpad buttons use karein.",
            )
            return True

        if state == "acc_waiting_2fa":
            await self.ctx.bot.delete_message(chat_id, msg_id)
            status = await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Verifying 2FA",
                title_html=f"{e.render_html('key')} {to_sans_bold('Verifying 2FA...')}",
                body="Password verify ho raha hai...",
            )
            st_id = int(status["message_id"])
            try:
                acc_id = await self.ctx.accounts.submit_2fa_password(user_id, text)
            except Exception as exc:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="2FA Error",
                    title_html=f"{e.render_html('cancel')} {to_sans_bold('2FA Error')}",
                    body=f"{exc}\nSahi password dobara bhejein:",
                    body_html=f"<code>{html.escape(str(exc))}</code><br>Sahi password dobara bhejein:",
                    rows=back_home_kb("acc:list", e),
                    replace_msg_id=st_id,
                )
                return True
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title=f"Account #{acc_id} Logged In!",
                title_html=f"{e.render_html('check')} {to_sans_bold(f'Account #{acc_id} Login Successful!')}",
                quote="Aapka 2FA password message delete kar diya gaya aur kahin save nahi kiya gaya.",
                rows=[
                    [icon_btn("Configure Account", f"acc:view:{acc_id}", "accounts", e, style="success")],
                    [icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
                ],
                replace_msg_id=st_id,
            )
            return True

        if state.startswith("acc_persona:"):
            account_id = int(state.split(":")[1])
            full_text = text.strip()
            await self.ctx.db.update_account(account_id, persona=full_text)
            self.ctx.clear_state(user_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Persona Updated",
                title_html=f"{e.render_html('check')} {to_sans_bold('Persona Updated!')}",
                body=f"Account #{account_id} ka poora persona save ho gaya ({len(full_text)} chars, koi limit nahi)!",
                rows=[[icon_btn("Open Account", f"acc:view:{account_id}", "accounts", e, style="success")]],
            )
            return True

        if state.startswith("acc_dm:"):
            account_id = int(state.split(":")[1])
            val = "" if text.strip().upper() == "CLEAR" else text.strip()[:600]
            if val:
                await self.ctx.db.update_account(account_id, dm_custom_reply=val, dm_enabled=1)
            else:
                await self.ctx.db.update_account(account_id, dm_custom_reply="")
            # Crucial: reset DM cooldowns so the new custom message sends immediately on the very next DM test!
            self.ctx.accounts.clear_dm_cooldowns(account_id)
            self.ctx.clear_state(user_id)
            note = (
                "Global default DM reply active (cooldown reset!)."
                if not val
                else "Custom DM reply saved, DM ON, aur purana cooldown reset ho gaya! Ab DM karke turant test kar lo."
            )
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="DM Reply Updated",
                title_html=f"{e.render_html('check')} {to_sans_bold('DM Reply Updated!')}",
                body=note,
                rows=[[icon_btn("Open Account", f"acc:view:{account_id}", "accounts", e, style="success")]],
            )
            return True

        return False
