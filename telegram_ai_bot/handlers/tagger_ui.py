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
from services.bot_api import (
    rich_table,
    to_sans_bold,
    to_small_caps,
)
from .context import AppContext
from .keyboards import back_home_kb, format_numpad_display, icon_btn, numpad_kb


class TaggerUI:
    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx

    # --- Wizard Screens ---
    async def show_account_picker(self, chat_id: int, msg_id: int) -> None:
        e = self.ctx.emojis
        accounts = await self.ctx.db.list_accounts()
        if not accounts:
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="No Accounts Found",
                title_html=f"{e.render_html('warn')} {to_sans_bold('No Accounts Found')}",
                body="Pehle kam se kam ek account login karein!",
                rows=[
                    [icon_btn("Add Account", "acc:add", "add", e, style="success")],
                    [icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
                ],
                replace_msg_id=msg_id,
            )
            return
        kb = [
            [icon_btn(f"#{a['id']} {a['display_name'][:22]}", f"tag:acc:{a['id']}", "online" if a.get("status") == "online" else "accounts", e, style="primary", premium_font=False)]
            for a in accounts[:15]
        ]
        kb.append([
            icon_btn("Active Schedules", "tag:schedules", "schedule", e, style="primary"),
            icon_btn("Dashboard", "dash:home", "home", e, style="primary"),
        ])
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Revive & Tag — Select Account",
            title_html=f"{e.render_html('rocket')} {to_sans_bold('Revive & Tag — Select Account')}",
            body="Kis Telegram ID se group me tagging / conversation starter chalana hai?",
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def show_group_picker(self, chat_id: int, msg_id: int, user_id: int, account_id: int, refresh: bool = False) -> None:
        e = self.ctx.emojis
        status_msg = await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Fetching Groups",
            title_html=f"{e.render_html('schedule')} {to_sans_bold('Fetching Groups...')}",
            body="Groups load ho rahe hain...",
            replace_msg_id=msg_id,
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
            groups = await self.ctx.tagger.scan_groups(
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
                rows=back_home_kb("tag:start", e),
                replace_msg_id=cur_msg_id,
            )
            return
        if not groups:
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="No Groups Found",
                title_html=f"{e.render_html('warn')} {to_sans_bold('No Groups Found')}",
                body="Is account me koi group nahi mila.",
                rows=back_home_kb("tag:start", e),
                replace_msg_id=cur_msg_id,
            )
            return
        self.ctx.draft(user_id)["account_id"] = account_id
        kb = [
            [icon_btn(g["title"][:26], f"tag:grp:{g['group_id']}", "crown" if g.get("is_admin") else "group", e, style="success" if g.get("is_admin") else "primary", premium_font=False)]
            for g in groups[:18]
        ]
        kb.append([
            icon_btn("Refresh List", f"tag:grpref:{account_id}", "refresh", e, style="primary"),
            icon_btn("Accounts", "tag:start", "back", e, style="primary"),
        ])
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title=f"Select Target Group ({len(groups)})",
            title_html=f"{e.render_html('group')} {to_sans_bold(f'Select Target Group ({len(groups)})')}",
            quote="Green / Crown groups = Admin privileges active. Cached list instant khulti hai.",
            rows=kb,
            replace_msg_id=cur_msg_id,
        )

    async def show_message_mode(self, chat_id: int, msg_id: int) -> None:
        e = self.ctx.emojis
        kb = [
            [icon_btn("AI Auto-Gen (APInex)", "tag:mode:ai_autogen", "spark", e, style="success")],
            [
                icon_btn("Dynamic 100+", "tag:mode:dynamic", "fire", e, style="primary"),
                icon_btn("Custom Text", "tag:mode:custom", "dm", e, style="primary"),
            ],
            [
                icon_btn("Good Morning", "tag:tpl:gm", "star", e, style="primary"),
                icon_btn("Good Night", "tag:tpl:gn", "gem", e, style="primary"),
            ],
            [
                icon_btn("Happy Birthday", "tag:tpl:hbd", "gift", e, style="primary"),
                icon_btn("Announcement", "tag:tpl:ann", "bell", e, style="primary"),
            ],
            [icon_btn("Media + Caption", "tag:mode:media", "media", e, style="primary")],
            [
                icon_btn("Back", "tag:start", "back", e, style="primary"),
                icon_btn("Dashboard", "dash:home", "home", e, style="primary"),
            ],
        ]
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Choose Message Mode",
            title_html=f"{e.render_html('chat')} {to_sans_bold('Choose Message Mode')}",
            body="AI Auto-Gen fresh chulbule Hinglish lines banayega, ya Dynamic 100+ / Custom / Templates / Media choose karein.",
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def show_target_picker(self, chat_id: int, msg_id: int) -> None:
        e = self.ctx.emojis
        kb = [
            [icon_btn("Active Today (Best)", "tag:tgt:active", "online", e, style="success")],
            [
                icon_btn("All Members", "tag:tgt:all", "accounts", e, style="primary"),
                icon_btn("Zombies / Inactive", "tag:tgt:zombies", "wolf", e, style="primary"),
            ],
            [
                icon_btn("Contacts Only", "tag:tgt:contacts", "dm", e, style="primary"),
                icon_btn("Admins Only", "tag:tgt:admins", "crown", e, style="primary"),
            ],
            [
                icon_btn("Modes", "tag:back_modes", "back", e, style="primary"),
                icon_btn("Dashboard", "dash:home", "home", e, style="primary"),
            ],
        ]
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Target Members Filter",
            title_html=f"{e.render_html('target')} {to_sans_bold('Target Members Filter')}",
            quote="Bots, deleted accounts aur anonymous admins auto-skip hote hain.",
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def show_speed_picker(self, chat_id: int, msg_id: int) -> None:
        e = self.ctx.emojis
        kb = [
            [icon_btn("Slow & Safe (1.5s–6s)", "tag:spd:slow", "turtle", e, style="success")],
            [icon_btn("Medium (0.8s–3s)", "tag:spd:medium", "bolt", e, style="primary")],
            [icon_btn("Fast (0.5s–1.5s)", "tag:spd:fast", "rocket", e, style="danger")],
            [icon_btn("Target", "tag:back_tgt", "back", e, style="primary"), icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
        ]
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Anti-Ban Smart Delay",
            title_html=f"{e.render_html('speed')} {to_sans_bold('Anti-Ban Smart Delay')}",
            quote="Har tag se pehle live typing... status dikhta hai.",
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def show_batch_picker(self, chat_id: int, msg_id: int, user_id: int) -> None:
        e = self.ctx.emojis
        d = self.ctx.draft(user_id)
        em = bool(d.get("emoji_mode", False))
        kb = [
            [icon_btn(f"Emoji Ghost Mode: {'ON' if em else 'OFF'}", "tag:toggle_emoji", "ghost", e, style="success" if em else "primary")],
            [
                icon_btn("1 ID (Risky)", "tag:batch:1", "warn", e, style="danger"),
                icon_btn("3 IDs (Safe)", "tag:batch:3", "admin", e, style="success"),
            ],
            [
                icon_btn("5 IDs (Best)", "tag:batch:5", "fire", e, style="success"),
                icon_btn("8 IDs", "tag:batch:8", "bolt", e, style="primary"),
            ],
            [
                icon_btn("10 IDs", "tag:batch:10", "rocket", e, style="success"),
                icon_btn("Custom Batch", "tag:batch:custom", "stats", e, style="primary"),
            ],
            [icon_btn("Speed", "tag:back_spd", "back", e, style="primary"), icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
        ]
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Multi-Tagging Batch Size",
            title_html=f"{e.render_html('stats')} {to_sans_bold('Multi-Tagging Batch Size')}",
            quote="Ek message me multiple IDs tag karne se FloodWait risk kam hota hai.",
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def show_confirm(self, chat_id: int, msg_id: int, user_id: int) -> None:
        e = self.ctx.emojis
        d = self.ctx.draft(user_id)
        pin_on = bool(d.get("auto_pin", False))
        del_m = int(d.get("auto_delete_mins", 0))
        rep_id = d.get("reply_to_msg_id")
        reply_ai = bool(d.get("auto_reply_only", True))
        preview = (
            "AI Auto-Gen (APInex)"
            if d.get("msg_mode") == "ai_autogen"
            else ("Dynamic 100+ Lines" if d.get("msg_mode") == "dynamic" else str(d.get("message", ""))[:50])
        )
        tbl = rich_table(
            headers=[to_small_caps("Setting"), to_small_caps("Value")],
            rows=[
                ((f"{e.get_unicode('accounts')} {to_small_caps('Account')}", f"{e.render_html('accounts')} {to_small_caps('Account')}"), f"#{d.get('account_id')}"),
                ((f"{e.get_unicode('group')} {to_small_caps('Group')}", f"{e.render_html('group')} {to_small_caps('Group')}"), (str(d.get("group_title", ""))[:24], html.escape(str(d.get("group_title", ""))[:24]))),
                ((f"{e.get_unicode('spark')} {to_small_caps('Mode')}", f"{e.render_html('spark')} {to_small_caps('Mode')}"), (preview, html.escape(preview))),
                ((f"{e.get_unicode('target')} {to_small_caps('Target / Limit')}", f"{e.render_html('target')} {to_small_caps('Target / Limit')}"), f"{str(d.get('target_type', 'active')).upper()} / {d.get('limit', 50)}"),
                ((f"{e.get_unicode('speed')} {to_small_caps('Speed / Batch')}", f"{e.render_html('speed')} {to_small_caps('Speed / Batch')}"), f"{str(d.get('speed', 'slow')).upper()} / {d.get('batch_size', 5)}"),
                ((f"{e.get_unicode('ghost')} {to_small_caps('Emoji Ghost')}", f"{e.render_html('ghost')} {to_small_caps('Emoji Ghost')}"), "ON" if d.get("emoji_mode") else "OFF"),
                ((f"{e.get_unicode('pin')} {to_small_caps('Pin / Auto-Del')}", f"{e.render_html('pin')} {to_small_caps('Pin / Auto-Del')}"), f"{'ON' if pin_on else 'OFF'} / {f'{del_m}m' if del_m else 'OFF'}"),
                ((f"{e.get_unicode('link')} {to_small_caps('Reply-to-Post')}", f"{e.render_html('link')} {to_small_caps('Reply-to-Post')}"), f"#{rep_id}" if rep_id else "None"),
                ((f"{e.get_unicode('brand')} {to_small_caps('Reply-Only AI')}", f"{e.render_html('brand')} {to_small_caps('Reply-Only AI')}"), "ON" if reply_ai else "OFF"),
            ],
        )
        kb = [
            [
                icon_btn(f"Auto-Pin: {'ON' if pin_on else 'OFF'}", "tag:tgl_pin", "pin", e, style="success" if pin_on else "primary"),
                icon_btn(f"Auto-Del: {f'{del_m}m' if del_m else 'OFF'}", "tag:tgl_del", "trash", e, style="success" if del_m else "primary"),
            ],
            [
                icon_btn(f"Reply-AI: {'ON' if reply_ai else 'OFF'}", "tag:tgl_ai", "brand", e, style="success" if reply_ai else "danger"),
                icon_btn("Reply Post Link", "tag:set_reply", "link", e, style="primary"),
            ],
            [icon_btn("Start Tagging Now", "tag:run_now", "rocket", e, style="success")],
            [
                icon_btn("Schedule Later", "tag:sch_pad", "schedule", e, style="primary"),
                icon_btn("Cancel", "dash:home", "cancel", e, style="danger"),
            ],
        ]
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Confirm Group Revival",
            title_html=f"{e.render_html('check')} {to_sans_bold('Confirm Group Revival')}",
            table=tbl,
            rows=kb,
            replace_msg_id=msg_id,
        )

    async def show_schedules(self, chat_id: int, msg_id: int) -> None:
        e = self.ctx.emojis
        items = await self.ctx.db.list_pending_schedules()
        if not items:
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Active Scheduled Tagging",
                title_html=f"{e.render_html('schedule')} {to_sans_bold('Active Scheduled Tagging')}",
                body="Koi pending schedule nahi hai.",
                rows=[
                    [icon_btn("Create Tagging Task", "tag:start", "add", e, style="success")],
                    [icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
                ],
                replace_msg_id=msg_id,
            )
            return
        kb: List[List[Dict[str, Any]]] = []
        table_rows = []
        for s in items[:12]:
            mins = max(0, int((float(s["run_at"]) - time.time()) / 60))
            table_rows.append((
                (str(s["id"]), f"{e.render_html('schedule')} <code>{html.escape(str(s['id']))}</code>"),
                (str(s["group_title"])[:20], html.escape(str(s["group_title"])[:20])),
                (f"{mins}m", f"<b>{mins}m</b>"),
            ))
            kb.append([
                icon_btn(f"+10m ({s['id'][-4:]})", f"tag:schext:{s['id']}", "schedule", e, style="primary"),
                icon_btn(f"Cancel ({s['id'][-4:]})", f"tag:schdel:{s['id']}", "cancel", e, style="danger"),
            ])
        kb.append([icon_btn("Dashboard", "dash:home", "home", e, style="primary")])
        tbl = rich_table([to_small_caps("ID"), to_small_caps("Group"), to_small_caps("In")], table_rows)
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title="Active Scheduled Tagging",
            title_html=f"{e.render_html('schedule')} {to_sans_bold('Active Scheduled Tagging')}",
            table=tbl,
            rows=kb,
            replace_msg_id=msg_id,
        )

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

        e = self.ctx.emojis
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
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="AI Auto-Gen Tag Lines",
                    title_html=f"{e.render_html('spark')} {to_sans_bold('AI Auto-Gen Tag Lines (APInex)')}",
                    body="Koi optional topic/vibe hint bhejein (e.g. chai, late night gossip, weekend) ya SKIP likhein.",
                    body_html="Koi optional topic/vibe hint bhejein (e.g. <i>chai, late night gossip, weekend</i>)<br>ya <code>SKIP</code> bhejein random chulbule lines ke liye.",
                    rows=back_home_kb("tag:back_modes", e),
                    replace_msg_id=msg_id,
                )
            elif mode == "custom":
                d.pop("media_path", None)
                self.ctx.states[user_id] = "tag_custom_msg"
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Custom Tag Message",
                    title_html=f"{e.render_html('dm')} {to_sans_bold('Custom Tag Message')}",
                    body="Apna custom Hinglish tag message bhejein:",
                    rows=back_home_kb("tag:back_modes", e),
                    replace_msg_id=msg_id,
                )
            elif mode == "media":
                self.ctx.states[user_id] = "tag_media"
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Media + Caption",
                    title_html=f"{e.render_html('media')} {to_sans_bold('Media + Caption')}",
                    body="Koi bhi Photo, Video, ya GIF caption ke saath yahan bhejein:",
                    rows=back_home_kb("tag:back_modes", e),
                    replace_msg_id=msg_id,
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
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Custom Batch Size (1–25)",
                    title_html=f"{e.render_html('stats')} {to_sans_bold('Custom Batch Size (1–25)')}",
                    body=f"Value: {format_numpad_display('')}",
                    body_html=f"Value: <code>{format_numpad_display('')}</code>",
                    rows=numpad_kb("tagbat", "tag:back_spd", e),
                    replace_msg_id=msg_id,
                )
            else:
                d["batch_size"] = int(parts[2])
                d["pad_buf"] = ""
                await self.ctx.bot.answer_callback(cb_id, f"Batch: {d['batch_size']}")
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Total Members Limit (1–2000)",
                    title_html=f"{e.render_html('target')} {to_sans_bold('Total Members Limit (1–2000)')}",
                    body=f"Limit: {format_numpad_display('')}",
                    body_html=f"Limit: <code>{format_numpad_display('')}</code>",
                    rows=numpad_kb("taglim", "tag:back_spd", e),
                    replace_msg_id=msg_id,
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
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Reply-to-Post Link",
                title_html=f"{e.render_html('link')} {to_sans_bold('Reply-to-Post Link')}",
                body="Jis message pe reply karwana ho uska Telegram link ya message ID bhejein (CLEAR to remove):",
                body_html="Jis message pe reply karwana ho uska Telegram link ya message ID bhejein (<code>CLEAR</code> to remove):",
                rows=back_home_kb("tag:back_confirm", e),
                replace_msg_id=msg_id,
            )
        elif act == "back_confirm":
            self.ctx.clear_state(user_id)
            await self.ctx.bot.answer_callback(cb_id)
            await self.show_confirm(chat_id, msg_id, user_id)
        elif act == "run_now":
            await self.ctx.bot.answer_callback(cb_id, "Campaign started!")
            job_id = uuid.uuid4().hex[:10]
            payload = dict(d)
            sent = await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Tagging Started!",
                title_html=f"{e.render_html('rocket')} {to_sans_bold('Tagging Shuru Ho Gayi!')}",
                body="Members scan & tag ho rahe hain...",
                rows=[[icon_btn("STOP TAGGING", f"tag:stop:{job_id}", "stop", e, style="danger")]],
                replace_msg_id=msg_id,
            )
            asyncio.create_task(self._run_with_ui(job_id, user_id, chat_id, int(sent["message_id"]), payload))
        elif act == "stop":
            self.ctx.tagger.stop_job(parts[2])
            await self.ctx.bot.answer_callback(cb_id, "Stop request sent!", show_alert=True)
        elif act == "sch_pad":
            d["pad_buf"] = ""
            await self.ctx.bot.answer_callback(cb_id)
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Schedule Delay (Minutes)",
                title_html=f"{e.render_html('schedule')} {to_sans_bold('Schedule Delay (Minutes)')}",
                body=f"Minutes: {format_numpad_display('')}",
                body_html=f"Minutes: <code>{format_numpad_display('')}</code>",
                rows=numpad_kb("tagsch", "tag:back_confirm", e),
                replace_msg_id=msg_id,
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
        e = self.ctx.emojis
        stop_rows = [[icon_btn("STOP TAGGING", f"tag:stop:{job_id}", "stop", e, style="danger")]]

        async def _progress(text: str) -> None:
            try:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Live Tagging Progress",
                    title_html=f"{e.render_html('fire')} {to_sans_bold('Live Tagging Progress')}",
                    body=text,
                    body_html=f"<code>{html.escape(text)}</code>",
                    rows=stop_rows,
                    replace_msg_id=msg_id,
                    try_edit=True,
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
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Tagging Error",
                    title_html=f"{e.render_html('cancel')} {to_sans_bold('Tagging Error')}",
                    body=str(res["error"]),
                    body_html=f"<code>{html.escape(str(res['error']))}</code>",
                    rows=back_home_kb("dash:home", e),
                    replace_msg_id=msg_id,
                )
            else:
                state_lbl = "Stopped" if res.get("stopped") else "Complete"
                ai_note = (
                    "Reply-Only AI listening active hai — ab koi bhi reply karega to ID chulbula Hinglish jawab degi!"
                    if payload.get("auto_reply_only", True)
                    else ""
                )
                tbl = rich_table(
                    headers=[to_small_caps("Result"), to_small_caps("Value")],
                    rows=[
                        ((f"{e.get_unicode('check')} {to_small_caps('Status')}", f"{e.render_html('check')} {to_small_caps('Status')}"), state_lbl),
                        ((f"{e.get_unicode('accounts')} {to_small_caps('Tagged')}", f"{e.render_html('accounts')} {to_small_caps('Tagged')}"), f"{res['tagged']} / {res.get('total', res['tagged'])}"),
                    ],
                )
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title=f"Tagging {state_lbl}!",
                    title_html=f"{e.render_html('check')} {to_sans_bold(f'Tagging {state_lbl}!')}",
                    table=tbl,
                    quote=ai_note,
                    rows=[[icon_btn("Dashboard", "dash:home", "home", e, style="success")]],
                    replace_msg_id=msg_id,
                )
                if not res.get("stopped") and self.ctx.emojis.done_sticker_id:
                    await self.ctx.bot.send_sticker(chat_id, self.ctx.emojis.done_sticker_id)
        except Exception as exc:
            await self.ctx.bot.send_rich_panel(
                chat_id,
                title="Tagging Error",
                title_html=f"{e.render_html('cancel')} {to_sans_bold('Tagging Error')}",
                body=str(exc),
                body_html=f"<code>{html.escape(str(exc))}</code>",
                rows=back_home_kb("dash:home", e),
                replace_msg_id=msg_id,
            )

    async def _handle_pad(self, cb_id: str, user_id: int, chat_id: int, msg_id: int, data: str) -> None:
        e = self.ctx.emojis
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
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Total Members Limit (1–2000)",
                    title_html=f"{e.render_html('target')} {to_sans_bold('Total Members Limit (1–2000)')}",
                    body=f"Limit: {format_numpad_display('')}",
                    body_html=f"Limit: <code>{format_numpad_display('')}</code>",
                    rows=numpad_kb("taglim", "tag:back_spd", e),
                    replace_msg_id=msg_id,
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
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Tagging Scheduled!",
                    title_html=f"{e.render_html('schedule')} {to_sans_bold('Tagging Scheduled!')}",
                    body=f"ID: {sid} — starts in {val} min(s).",
                    body_html=f"ID: <code>{sid}</code> — starts in <b>{val} min(s)</b>.",
                    rows=[
                        [icon_btn("View Schedules", "tag:schedules", "schedule", e, style="success")],
                        [icon_btn("Dashboard", "dash:home", "home", e, style="primary")],
                    ],
                    replace_msg_id=msg_id,
                )
                return
        else:
            if len(buf) < 6:
                buf += key

        d["pad_buf"] = buf
        title = {"tagbat": "Custom Batch Size (1–25)", "taglim": "Total Members Limit (1–2000)", "tagsch": "Schedule Delay (Minutes)"}[prefix]
        cancel_cb = "tag:back_confirm" if prefix == "tagsch" else "tag:back_spd"
        await self.ctx.bot.answer_callback(cb_id)
        await self.ctx.bot.send_rich_panel(
            chat_id,
            title=title,
            title_html=f"{e.render_html('stats')} {to_sans_bold(title)}",
            body=f"Value: {format_numpad_display(buf)}",
            body_html=f"Value: <code>{format_numpad_display(buf)}</code>",
            rows=numpad_kb(prefix, cancel_cb, e),
            replace_msg_id=msg_id,
            try_edit=True,
        )

    # --- Text & Media Input Routing ---
    async def handle_message(self, user_id: int, chat_id: int, message: Dict[str, Any]) -> bool:
        e = self.ctx.emojis
        state = self.ctx.states.get(user_id, "")
        text = str(message.get("text") or message.get("caption") or "").strip()
        d = self.ctx.draft(user_id)

        if state == "tag_topic_hint":
            d["topic_hint"] = "" if text.upper() == "SKIP" else text[:120]
            self.ctx.clear_state(user_id)
            sent = await self.ctx.bot.send_rich_panel(chat_id, title="Hint Saved", title_html=f"{e.render_html('check')} {to_sans_bold('Hint Saved')}")
            await self.show_target_picker(chat_id, int(sent["message_id"]))
            return True

        if state == "tag_custom_msg":
            d["message"] = text[:1000]
            self.ctx.clear_state(user_id)
            sent = await self.ctx.bot.send_rich_panel(chat_id, title="Message Saved", title_html=f"{e.render_html('check')} {to_sans_bold('Message Saved')}")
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
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Media Required",
                    title_html=f"{e.render_html('warn')} {to_sans_bold('Media Required')}",
                    body="Photo, Video, ya GIF bhejein!",
                    rows=back_home_kb("tag:back_modes", e),
                )
                return True
            dest = Path(tempfile.gettempdir()) / f"tg_tag_{uuid.uuid4().hex[:8]}{ext}"
            await self.ctx.bot.download_file(file_id, str(dest))
            d["media_path"] = str(dest)
            d["message"] = text or "Suno sab!"
            self.ctx.clear_state(user_id)
            sent = await self.ctx.bot.send_rich_panel(chat_id, title="Media Ready", title_html=f"{e.render_html('check')} {to_sans_bold('Media Ready')}")
            await self.show_target_picker(chat_id, int(sent["message_id"]))
            return True

        if state == "tag_reply_link":
            if text.upper() == "CLEAR":
                d.pop("reply_to_msg_id", None)
                self.ctx.clear_state(user_id)
                sent = await self.ctx.bot.send_rich_panel(chat_id, title="Reply Cleared", title_html=f"{e.render_html('check')} {to_sans_bold('Reply Cleared')}")
                await self.show_confirm(chat_id, int(sent["message_id"]), user_id)
                return True
            rid = extract_reply_message_id(text)
            if not rid:
                await self.ctx.bot.send_rich_panel(
                    chat_id,
                    title="Invalid Link",
                    title_html=f"{e.render_html('cancel')} {to_sans_bold('Invalid Link')}",
                    body="Valid Telegram post link ya numeric Message ID bhejein.",
                    rows=back_home_kb("tag:back_confirm", e),
                )
                return True
            d["reply_to_msg_id"] = rid
            self.ctx.clear_state(user_id)
            sent = await self.ctx.bot.send_rich_panel(chat_id, title=f"Reply Set #{rid}", title_html=f"{e.render_html('check')} {to_sans_bold(f'Reply Set #{rid}')}")
            await self.show_confirm(chat_id, int(sent["message_id"]), user_id)
            return True

        return False
