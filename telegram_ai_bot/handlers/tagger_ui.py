"""Full Group Revival & Tagging Wizard UI (Templates, Dynamic, Custom, Media, AI Auto-Gen, Schedules)."""

from __future__ import annotations

import asyncio
import html
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

from config.constants import TAG_TEMPLATES
from engine.tagger import extract_reply_message_id
from services.bot_api import build_inline_button as btn
from .context import AppContext
from .keyboards import back_home_kb, format_numpad_display, numpad_kb


class TaggerUI:
    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx

    # --- Wizard Screens ---
    async def show_account_picker(self, chat_id: int, msg_id: int) -> None:
        accounts = await self.ctx.db.list_accounts()
        if not accounts:
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                "Pehle kam se kam ek account login karein!",
                buttons=[[btn("➕ Add Account", "acc:add", style="success")], [btn("🏠 Dashboard", "dash:home")]],
            )
            return
        kb = [[btn(f"#{a['id']} {a['display_name'][:24]}", f"tag:acc:{a['id']}", style="primary")] for a in accounts[:15]]
        kb.append([btn("⏰ Active Schedules", "tag:schedules"), btn("🏠 Dashboard", "dash:home")])
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            "<b>Revive & Tag Group — Select Account</b>\n\n"
            "Kis Telegram ID se group me tagging / conversation starter chalana hai?",
            buttons=kb,
        )

    async def show_group_picker(self, chat_id: int, msg_id: int, user_id: int, account_id: int, refresh: bool = False) -> None:
        await self.ctx.bot.edit_message(chat_id, msg_id, "⏳ Groups fetch ho rahe hain...")
        try:
            groups = await self.ctx.tagger.scan_groups(
                account_id,
                force_refresh=refresh,
                on_progress=lambda m: self.ctx.bot.edit_message(chat_id, msg_id, f"<code>{html.escape(m)}</code>"),
            )
        except Exception as exc:
            await self.ctx.bot.edit_message(
                chat_id, msg_id, f"❌ {html.escape(str(exc))}", buttons=back_home_kb("tag:start")
            )
            return
        if not groups:
            await self.ctx.bot.edit_message(
                chat_id, msg_id, "Is account me koi group nahi mila.", buttons=back_home_kb("tag:start")
            )
            return
        self.ctx.draft(user_id)["account_id"] = account_id
        kb = [
            [btn(f"{'👑 ' if g.get('is_admin') else ''}{g['title'][:28]}", f"tag:grp:{g['group_id']}")]
            for g in groups[:18]
        ]
        kb.append([btn("🔄 Refresh List", f"tag:grpref:{account_id}"), btn("🔙 Accounts", "tag:start")])
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            f"<b>Select Target Group ({len(groups)} found)</b>\n"
            "<i>(👑 = Admin group; cached list instant khulti hai.)</i>",
            buttons=kb,
        )

    async def show_message_mode(self, chat_id: int, msg_id: int) -> None:
        kb = [
            [btn("✨ AI Auto-Gen (APInex Quirky)", "tag:mode:ai_autogen", style="success")],
            [btn("🎲 Dynamic 100+ Hinglish", "tag:mode:dynamic", style="primary"), btn("✍️ Custom Text", "tag:mode:custom")],
            [btn("🌅 Good Morning", "tag:tpl:gm"), btn("🌙 Good Night", "tag:tpl:gn")],
            [btn("🎂 Happy Birthday", "tag:tpl:hbd"), btn("📢 Announcement", "tag:tpl:ann")],
            [btn("🖼️ Media + Caption", "tag:mode:media", style="primary")],
            [btn("🔙 Back", "tag:start"), btn("🏠 Dashboard", "dash:home")],
        ]
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            "<b>Choose Message Mode</b>\n\n"
            "• <b>AI Auto-Gen</b>: APInex fresh chulbule Hinglish lines banayega!\n"
            "• <b>Dynamic 100+</b>: Purane bot ki 100+ VC/Group lines\n"
            "• <b>Custom / Templates / Media</b>: Apna message ya Photo/Video/GIF",
            buttons=kb,
        )

    async def show_target_picker(self, chat_id: int, msg_id: int) -> None:
        kb = [
            [btn("🟢 Active Today (Recommended)", "tag:tgt:active", style="success")],
            [btn("🌐 All Members", "tag:tgt:all"), btn("😴 Zombies / Inactive", "tag:tgt:zombies")],
            [btn("📇 Contacts Only", "tag:tgt:contacts"), btn("👑 Admins Only", "tag:tgt:admins")],
            [btn("🔙 Modes", "tag:back_modes"), btn("🏠 Dashboard", "dash:home")],
        ]
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            "<b>Target Members Filter</b>\nBots, deleted accounts aur anonymous admins auto-skip hote hain.",
            buttons=kb,
        )

    async def show_speed_picker(self, chat_id: int, msg_id: int) -> None:
        kb = [
            [btn("🐢 Slow & Safe (1.5s–6s)", "tag:spd:slow", style="success")],
            [btn("⚡ Medium (0.8s–3s)", "tag:spd:medium", style="primary")],
            [btn("🚀 Fast (0.5s–1.5s)", "tag:spd:fast", style="danger")],
            [btn("🔙 Target", "tag:back_tgt")],
        ]
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            "<b>Anti-Ban Smart Delay Speed</b>\nHar tag se pehle live <i>typing...</i> status dikhta hai.",
            buttons=kb,
        )

    async def show_batch_picker(self, chat_id: int, msg_id: int, user_id: int) -> None:
        d = self.ctx.draft(user_id)
        em = bool(d.get("emoji_mode", False))
        kb = [
            [btn(f"👻 Emoji Ghost Mode: {'ON' if em else 'OFF'}", "tag:toggle_emoji", style="success" if em else "primary")],
            [btn("⚠️ 1 ID (High Risk)", "tag:batch:1", style="danger"), btn("🛡️ 3 IDs (Safe)", "tag:batch:3", style="success")],
            [btn("🔥 5 IDs (Best)", "tag:batch:5", style="success"), btn("⚡ 8 IDs", "tag:batch:8", style="primary")],
            [btn("🚀 10 IDs", "tag:batch:10", style="success"), btn("🔢 Custom Batch", "tag:batch:custom")],
            [btn("🔙 Speed", "tag:back_spd")],
        ]
        await self.ctx.bot.edit_message(
            chat_id,
            msg_id,
            "<b>Multi-Tagging Batch Size</b>\n"
            "Ek message me multiple IDs tag karne se FloodWait risk kam hota hai.",
            buttons=kb,
        )

    async def show_confirm(self, chat_id: int, msg_id: int, user_id: int) -> None:
        d = self.ctx.draft(user_id)
        pin_on = bool(d.get("auto_pin", False))
        del_m = int(d.get("auto_delete_mins", 0))
        rep_id = d.get("reply_to_msg_id")
        reply_ai = bool(d.get("auto_reply_only", True))
        preview = (
            "AI Auto-Gen (APInex)"
            if d.get("msg_mode") == "ai_autogen"
            else ("Dynamic 100+ Lines" if d.get("msg_mode") == "dynamic" else html.escape(str(d.get("message", ""))[:80]))
        )
        text = (
            "<b>Confirm Group Revival / Tagging</b>\n\n"
            f"• Account: <b>#{d.get('account_id')}</b>\n"
            f"• Group: <b>{html.escape(str(d.get('group_title', '')))}</b>\n"
            f"• Mode: <b>{preview}</b>\n"
            f"• Target: <b>{str(d.get('target_type', 'active')).upper()}</b> | Limit: <b>{d.get('limit', 50)}</b>\n"
            f"• Speed: <b>{str(d.get('speed', 'slow')).upper()}</b> | Batch: <b>{d.get('batch_size', 5)}</b>\n"
            f"• Emoji Mode: <b>{'ON 👻' if d.get('emoji_mode') else 'OFF'}</b>\n"
            f"• Auto-Pin: <b>{'ON' if pin_on else 'OFF'}</b> | Auto-Delete: <b>{f'{del_m}m' if del_m else 'OFF'}</b>\n"
            f"• Reply-to-Post: <b>{f'#{rep_id}' if rep_id else 'None'}</b>\n"
            f"• Reply-Only AI After Tag: <b>{'ON' if reply_ai else 'OFF'}</b>"
        )
        kb = [
            [
                btn(f"📌 Auto-Pin: {'ON' if pin_on else 'OFF'}", "tag:tgl_pin", style="success" if pin_on else "primary"),
                btn(f"🗑️ Auto-Del: {f'{del_m}m' if del_m else 'OFF'}", "tag:tgl_del", style="success" if del_m else "primary"),
            ],
            [
                btn(f"🤖 Reply-AI: {'ON' if reply_ai else 'OFF'}", "tag:tgl_ai", style="success" if reply_ai else "danger"),
                btn("💬 Reply Post Link", "tag:set_reply"),
            ],
            [btn("✅ Start Tagging Now", "tag:run_now", style="success")],
            [btn("⏰ Schedule Later", "tag:sch_pad", style="primary"), btn("❌ Cancel", "dash:home", style="danger")],
        ]
        await self.ctx.bot.edit_message(chat_id, msg_id, text, buttons=kb)

    async def show_schedules(self, chat_id: int, msg_id: int) -> None:
        items = await self.ctx.db.list_pending_schedules()
        if not items:
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                "<b>Active Scheduled Tagging</b>\n\nKoi pending schedule nahi hai.",
                buttons=[[btn("➕ Create Tagging Task", "tag:start", style="success")], [btn("🏠 Dashboard", "dash:home")]],
            )
            return
        kb: List[List[Dict[str, Any]]] = []
        lines = ["<b>Active Scheduled Tagging</b>", ""]
        for s in items[:12]:
            mins = max(0, int((float(s["run_at"]) - time.time()) / 60))
            lines.append(f"• <code>{s['id']}</code> — {html.escape(str(s['group_title']))} (in <b>{mins}m</b>)")
            kb.append([
                btn(f"+10m ({s['id'][-4:]})", f"tag:schext:{s['id']}", style="primary"),
                btn(f"Cancel ({s['id'][-4:]})", f"tag:schdel:{s['id']}", style="danger"),
            ])
        kb.append([btn("🏠 Dashboard", "dash:home")])
        await self.ctx.bot.edit_message(chat_id, msg_id, "\n".join(lines), buttons=kb)

    # --- Callback Routing ---
    async def handle_callback(self, cb_id: str, user_id: int, chat_id: int, msg_id: int, data: str) -> bool:
        if not data.startswith(("tag:", "taglim:", "tagbat:", "tagsch:")):
            return False
        if not await self.ctx.is_allowed(user_id, "tagger"):
            await self.ctx.bot.answer_callback(cb_id, "Permission denied", show_alert=True)
            return True

        if data.startswith(("taglim:", "tagbat:", "tagsch:")):
            await self._handle_pad(cb_id, user_id, chat_id, msg_id, data)
            return True

        parts = data.split(":")
        act = parts[1]
        d = self.ctx.draft(user_id)

        if act == "start":
            self.ctx.drafts[user_id] = {"auto_reply_only": True, "batch_size": 5, "limit": 50, "speed": "slow"}
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_account_picker(chat_id, msg_id)
        elif act == "acc":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_group_picker(chat_id, msg_id, user_id, int(parts[2]), refresh=False)
        elif act == "grpref":
            await self.ctx.bot.answer_callback(cb_id, "Refreshing...")
            await self.show_group_picker(chat_id, msg_id, user_id, int(parts[2]), refresh=True)
        elif act == "grp":
            gid = int(parts[2])
            cached = await self.ctx.db.get_group_cache(int(d.get("account_id", 0)))
            meta = next((g for g in cached if int(g["group_id"]) == gid), {})
            d["group_id"] = gid
            d["group_title"] = str(meta.get("title", f"Group {gid}"))
            d["access_hash"] = int(meta.get("access_hash", 0))
            d.pop("media_path", None)
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_message_mode(chat_id, msg_id)
        elif act == "back_modes":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_message_mode(chat_id, msg_id)
        elif act == "back_tgt":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_target_picker(chat_id, msg_id)
        elif act == "back_spd":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_speed_picker(chat_id, msg_id)
        elif act == "tpl":
            d["msg_mode"] = "custom"
            d["message"] = TAG_TEMPLATES.get(parts[2], "Kya haal chaal sabke?")
            d.pop("media_path", None)
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_target_picker(chat_id, msg_id)
        elif act == "mode":
            mode = parts[2]
            d["msg_mode"] = mode
            await self.ctx.bot.answer_callback(cb_id)
            if mode == "dynamic":
                d.pop("media_path", None)
                await self.show_target_picker(chat_id, msg_id)
            elif mode == "ai_autogen":
                d.pop("media_path", None)
                self.ctx.states[user_id] = "tag_topic_hint"
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    "<b>AI Auto-Gen Tag Lines (APInex)</b>\n\n"
                    "Koi optional topic/vibe hint bhejein (e.g. <i>chai, late night gossip, weekend</i>)\n"
                    "ya <code>SKIP</code> bhejein random chulbule lines ke liye.",
                    buttons=back_home_kb("tag:back_modes"),
                )
            elif mode == "custom":
                d.pop("media_path", None)
                self.ctx.states[user_id] = "tag_custom_msg"
                await self.ctx.bot.edit_message(
                    chat_id, msg_id, "✍️ Apna custom Hinglish tag message bhejein:", buttons=back_home_kb("tag:back_modes")
                )
            elif mode == "media":
                self.ctx.states[user_id] = "tag_media"
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    "🖼️ Koi bhi <b>Photo, Video, ya GIF</b> caption ke saath yahan bhejein:",
                    buttons=back_home_kb("tag:back_modes"),
                )
        elif act == "tgt":
            d["target_type"] = parts[2]
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_speed_picker(chat_id, msg_id)
        elif act == "spd":
            d["speed"] = parts[2]
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_batch_picker(chat_id, msg_id, user_id)
        elif act == "toggle_emoji":
            d["emoji_mode"] = not bool(d.get("emoji_mode", False))
            await self.ctx.bot.answer_callback(cb_id, f"Emoji Mode: {'ON' if d['emoji_mode'] else 'OFF'}")
            await self.show_batch_picker(chat_id, msg_id, user_id)
        elif act == "batch":
            if parts[2] == "custom":
                d["pad_buf"] = ""
                await self.ctx.bot.answer_callback(cb_id)
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    f"<b>Custom Batch Size (1–25)</b>\nValue: <code>{format_numpad_display('')}</code>",
                    buttons=numpad_kb("tagbat", "tag:back_spd"),
                )
            else:
                d["batch_size"] = int(parts[2])
                d["pad_buf"] = ""
                await self.ctx.bot.answer_callback(cb_id, f"Batch: {d['batch_size']}")
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    f"<b>Total Members Limit (1–2000)</b>\nLimit: <code>{format_numpad_display('')}</code>",
                    buttons=numpad_kb("taglim", "tag:back_spd"),
                )
        elif act == "tgl_pin":
            d["auto_pin"] = not bool(d.get("auto_pin", False))
            await self.ctx.bot.answer_callback(cb_id, f"Auto-Pin: {'ON' if d['auto_pin'] else 'OFF'}")
            await self.show_confirm(chat_id, msg_id, user_id)
        elif act == "tgl_del":
            curr = int(d.get("auto_delete_mins", 0))
            d["auto_delete_mins"] = 1 if curr == 0 else (5 if curr == 1 else 0)
            await self.ctx.bot.answer_callback(cb_id, f"Auto-Delete: {d['auto_delete_mins']}m" if d["auto_delete_mins"] else "Auto-Delete OFF")
            await self.show_confirm(chat_id, msg_id, user_id)
        elif act == "tgl_ai":
            d["auto_reply_only"] = not bool(d.get("auto_reply_only", True))
            await self.ctx.bot.answer_callback(cb_id, f"Reply-Only AI: {'ON' if d['auto_reply_only'] else 'OFF'}")
            await self.show_confirm(chat_id, msg_id, user_id)
        elif act == "set_reply":
            self.ctx.states[user_id] = "tag_reply_link"
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                "Jis message pe reply karwana ho uska Telegram link ya message ID bhejein (<code>CLEAR</code> to remove):",
                buttons=back_home_kb("tag:back_confirm"),
            )
        elif act == "back_confirm":
            self.ctx.clear_state(user_id)
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_confirm(chat_id, msg_id, user_id)
        elif act == "run_now":
            await self.ctx.bot.answer_callback(cb_id, "Campaign started!")
            job_id = uuid.uuid4().hex[:10]
            payload = dict(d)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                "🚀 <b>Tagging Shuru Ho Gayi!</b>",
                buttons=[[btn("🛑 STOP TAGGING", f"tag:stop:{job_id}", style="danger")]],
            )
            asyncio.create_task(self._run_with_ui(job_id, user_id, chat_id, msg_id, payload))
        elif act == "stop":
            self.ctx.tagger.stop_job(parts[2])
            await self.ctx.bot.answer_callback(cb_id, "Stop request sent!", show_alert=True)
        elif act == "sch_pad":
            d["pad_buf"] = ""
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.edit_message(
                chat_id,
                msg_id,
                f"<b>Schedule Delay (Minutes)</b>\nMinutes: <code>{format_numpad_display('')}</code>",
                buttons=numpad_kb("tagsch", "tag:back_confirm"),
            )
        elif act == "schedules":
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_schedules(chat_id, msg_id)
        elif act == "schext":
            sid = parts[2]
            items = await self.ctx.db.list_pending_schedules()
            match = next((x for x in items if x["id"] == sid), None)
            if match:
                await self.ctx.db.update_schedule_run_at(sid, float(match["run_at"]) + 600)
                await self.ctx.bot.answer_callback(cb_id, "Extended +10 mins!")
            await self.show_schedules(chat_id, msg_id)
        elif act == "schdel":
            sid = parts[2]
            self.ctx.tagger.cancel_schedule_task(sid)
            await self.ctx.db.update_schedule_status(sid, "cancelled")
            await self.ctx.bot.answer_callback(cb_id, "Schedule cancelled!")
            await self.show_schedules(chat_id, msg_id)
        return True

    async def _run_with_ui(self, job_id: str, user_id: int, chat_id: int, msg_id: int, payload: Dict[str, Any]) -> None:
        async def _progress(text: str) -> None:
            try:
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    f"<b>Live Tagging Progress</b>\n\n<code>{html.escape(text)}</code>",
                    buttons=[[btn("🛑 STOP TAGGING", f"tag:stop:{job_id}", style="danger")]],
                )
            except Exception:
                pass

        try:
            res = await self.ctx.tagger.run_campaign(
                job_id=job_id,
                account_id=int(payload["account_id"]),
                group_id=int(payload["group_id"]),
                group_title=str(payload.get("group_title", "Group")),
                access_hash=int(payload.get("access_hash", 0)),
                options=payload,
                actor_id=user_id,
                on_progress=_progress,
            )
            if res.get("error"):
                await self.ctx.bot.edit_message(chat_id, msg_id, f"❌ {html.escape(str(res['error']))}", buttons=back_home_kb())
            else:
                state_lbl = "Stopped" if res.get("stopped") else "Complete"
                ai_note = (
                    "\n\nReply-Only AI listening active hai — ab koi bhi reply karega to ID chulbula Hinglish jawab degi!"
                    if payload.get("auto_reply_only", True)
                    else ""
                )
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    f"✅ <b>Tagging {state_lbl}!</b>\nTagged: <b>{res['tagged']}/{res.get('total', res['tagged'])}</b>{ai_note}",
                    buttons=[[btn("🏠 Dashboard", "dash:home", style="success")]],
                )
                if not res.get("stopped") and self.ctx.emojis.done_sticker_id:
                    await self.ctx.bot.send_sticker(chat_id, self.ctx.emojis.done_sticker_id)
        except Exception as exc:
            await self.ctx.bot.edit_message(chat_id, msg_id, f"❌ Tagging Error: <code>{html.escape(str(exc))}</code>", buttons=back_home_kb())

    async def _handle_pad(self, cb_id: str, user_id: int, chat_id: int, msg_id: int, data: str) -> None:
        prefix, key = data.split(":")
        d = self.ctx.draft(user_id)
        buf = str(d.get("pad_buf", ""))

        if key == "clear":
            buf = ""
        elif key == "submit":
            if not buf:
                await self.ctx.bot.answer_callback(cb_id, "Value enter karein!", show_alert=True)
                return
            val = int(buf)
            if prefix == "tagbat":
                if not 1 <= val <= 25:
                    await self.ctx.bot.answer_callback(cb_id, "Batch 1–25 ke beech hona chahiye.", show_alert=True)
                    return
                d["batch_size"] = val
                d["pad_buf"] = ""
                await self.ctx.bot.answer_callback(cb_id)
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    f"<b>Total Members Limit (1–2000)</b>\nLimit: <code>{format_numpad_display('')}</code>",
                    buttons=numpad_kb("taglim", "tag:back_spd"),
                )
                return
            if prefix == "taglim":
                if not 1 <= val <= 2000:
                    await self.ctx.bot.answer_callback(cb_id, "Limit 1–2000 ke beech hona chahiye.", show_alert=True)
                    return
                d["limit"] = val
                d["pad_buf"] = ""
                await self.ctx.bot.answer_callback(cb_id)
                await self.show_confirm(chat_id, msg_id, user_id)
                return
            if prefix == "tagsch":
                if val < 1 or val > 10080:
                    await self.ctx.bot.answer_callback(cb_id, "1 se 10080 minutes daalo.", show_alert=True)
                    return
                sid = uuid.uuid4().hex[:8]
                run_at = time.time() + val * 60
                await self.ctx.db.add_schedule(
                    schedule_id=sid,
                    account_id=int(d["account_id"]),
                    group_id=int(d["group_id"]),
                    group_title=str(d.get("group_title", "Group")),
                    access_hash=int(d.get("access_hash", 0)),
                    payload=dict(d),
                    run_at=run_at,
                    created_by=user_id,
                )
                self.ctx.tagger.start_schedule_task({
                    "id": sid,
                    "account_id": int(d["account_id"]),
                    "group_id": int(d["group_id"]),
                    "group_title": str(d.get("group_title", "Group")),
                    "access_hash": int(d.get("access_hash", 0)),
                    "payload": dict(d),
                    "run_at": run_at,
                    "created_by": user_id,
                })
                await self.ctx.bot.answer_callback(cb_id, "Scheduled!")
                await self.ctx.bot.edit_message(
                    chat_id,
                    msg_id,
                    f"⏰ <b>Tagging Scheduled!</b>\nID: <code>{sid}</code> — starts in <b>{val} min(s)</b>.",
                    buttons=[[btn("⏰ View Schedules", "tag:schedules"), btn("🏠 Dashboard", "dash:home")]],
                )
                return
        else:
            if len(buf) < 6:
                buf += key

        d["pad_buf"] = buf
        title = {"tagbat": "Custom Batch Size (1–25)", "taglim": "Total Members Limit (1–2000)", "tagsch": "Schedule Delay (Minutes)"}[prefix]
        await self.ctx.bot.answer_callback(cb_id)
        await self.ctx.bot.edit_message(
            chat_id, msg_id, f"<b>{title}</b>\nValue: <code>{format_numpad_display(buf)}</code>", buttons=numpad_kb(prefix, "tag:back_spd")
        )

    # --- Text & Media Input Routing ---
    async def handle_message(self, user_id: int, chat_id: int, message: Dict[str, Any]) -> bool:
        state = self.ctx.states.get(user_id, "")
        text = str(message.get("text") or message.get("caption") or "").strip()
        d = self.ctx.draft(user_id)

        if state == "tag_topic_hint":
            d["topic_hint"] = "" if text.upper() == "SKIP" else text[:120]
            self.ctx.clear_state(user_id)
            sent = await self.ctx.bot.send_message(chat_id, "✅ Hint saved!")
            await self.show_target_picker(chat_id, int(sent["message_id"]))
            return True

        if state == "tag_custom_msg":
            d["message"] = text[:1000]
            self.ctx.clear_state(user_id)
            sent = await self.ctx.bot.send_message(chat_id, "✅ Message saved!")
            await self.show_target_picker(chat_id, int(sent["message_id"]))
            return True

        if state == "tag_media":
            file_id = None
            ext = ".jpg"
            if message.get("photo"):
                file_id = message["photo"][-1]["file_id"]
                ext = ".jpg"
            elif message.get("video"):
                file_id = message["video"]["file_id"]
                ext = ".mp4"
            elif message.get("animation"):
                file_id = message["animation"]["file_id"]
                ext = ".mp4"
            if not file_id:
                await self.ctx.bot.send_message(chat_id, "⚠️ Photo, Video, ya GIF bhejein!")
                return True
            dest = Path(tempfile.gettempdir()) / f"tg_tag_{uuid.uuid4().hex[:8]}{ext}"
            await self.ctx.bot.download_file(file_id, str(dest))
            d["media_path"] = str(dest)
            d["message"] = text or "Suno sab!"
            self.ctx.clear_state(user_id)
            sent = await self.ctx.bot.send_message(chat_id, "✅ Media ready!")
            await self.show_target_picker(chat_id, int(sent["message_id"]))
            return True

        if state == "tag_reply_link":
            if text.upper() == "CLEAR":
                d.pop("reply_to_msg_id", None)
                self.ctx.clear_state(user_id)
                sent = await self.ctx.bot.send_message(chat_id, "✅ Reply post cleared.")
                await self.show_confirm(chat_id, int(sent["message_id"]), user_id)
                return True
            rid = extract_reply_message_id(text)
            if not rid:
                await self.ctx.bot.send_message(chat_id, "❌ Valid Telegram post link ya numeric Message ID bhejein.")
                return True
            d["reply_to_msg_id"] = rid
            self.ctx.clear_state(user_id)
            sent = await self.ctx.bot.send_message(chat_id, f"✅ Reply set to #{rid}")
            await self.show_confirm(chat_id, int(sent["message_id"]), user_id)
            return True

        return False
