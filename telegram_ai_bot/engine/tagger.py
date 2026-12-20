"""Complete Group Revival & Tagging Engine (upgraded from bot_dfa7b305.py + AI Auto-Gen mode)."""

from __future__ import annotations

import asyncio
import logging
import os
import random
import re
import time
from typing import Any, Callable, Awaitable, Dict, List, Optional, Sequence, Tuple

from config.constants import (
    DYNAMIC_MESSAGES,
    SPEED_MODES,
    SYSTEM_USER_IDS,
    TAG_EMOJIS,
)
from core.database import Database
from services.apinex_client import APInexClient
from services.backup_service import BackupService
from .account_manager import AccountManager

logger = logging.getLogger(__name__)


# --- Pure Helper Functions (Unit-Testable) ---
def format_progress_bar(current: int, total: int, length: int = 10) -> str:
    if total <= 0:
        return f"[{'░' * length}] 0%"
    pct = min(1.0, max(0.0, float(current) / float(total)))
    filled = int(round(pct * length))
    return f"[{'█' * filled}{'░' * (length - filled)}] {int(round(pct * 100))}%"


def chunk_members(items: Sequence[Any], batch_size: int) -> List[List[Any]]:
    size = max(1, int(batch_size))
    return [list(items[i : i + size]) for i in range(0, len(items), size)]


def format_batch_mentions(
    users: Sequence[Tuple[int, str]],
    emoji_mode: bool = False,
    rng: Optional[random.Random] = None,
) -> str:
    """Format a batch of (user_id, first_name) into Telegram Markdown mention links."""
    generator = rng or random
    if emoji_mode:
        pool = list(TAG_EMOJIS)
        chosen = generator.sample(pool, k=min(len(users), len(pool)))
        return " ".join(
            f"[{chosen[idx % len(chosen)]}](tg://user?id={uid})"
            for idx, (uid, _name) in enumerate(users)
        )
    return " , ".join(
        f"[{(name or 'member').replace('[', '').replace(']', '')}](tg://user?id={uid})"
        for uid, name in users
    )


def extract_reply_message_id(raw_link_or_id: str) -> Optional[int]:
    """Extract numeric message ID from a Telegram message link or raw ID string."""
    cleaned = (raw_link_or_id or "").strip().rstrip("/")
    if not cleaned:
        return None
    tail = cleaned.split("/")[-1].split("?")[0].strip()
    if re.fullmatch(r"\d+", tail):
        val = int(tail)
        return val if val >= 1 else None
    return None


def should_skip_participant(user: Any) -> bool:
    """Skip bots, deleted users, system IDs, and anonymous admins."""
    if getattr(user, "bot", False) or getattr(user, "deleted", False):
        return True
    if int(getattr(user, "id", 0) or 0) in SYSTEM_USER_IDS:
        return True
    participant = getattr(user, "participant", None)
    if participant:
        if getattr(participant, "anonymous", False):
            return True
        rights = getattr(participant, "admin_rights", None)
        if rights and getattr(rights, "anonymous", False):
            return True
    return False


ProgressCallback = Callable[[str], Awaitable[None]]


class TaggingEngine:
    """Runs live and scheduled tagging campaigns across any managed Telethon account."""

    def __init__(
        self,
        db: Database,
        account_manager: AccountManager,
        ai_client: APInexClient,
        backup: BackupService,
    ) -> None:
        self.db = db
        self.accounts = account_manager
        self.ai_client = ai_client
        self.backup = backup
        self._active_jobs: Dict[str, bool] = {}       # job_id -> running?
        self._schedule_tasks: Dict[str, asyncio.Task[None]] = {}

    def stop_job(self, job_id: str) -> None:
        self._active_jobs[job_id] = False

    def is_job_running(self, job_id: str) -> bool:
        return bool(self._active_jobs.get(job_id, False))

    # --- Cached Group Scanner ---
    async def scan_groups(
        self,
        account_id: int,
        force_refresh: bool = False,
        on_progress: Optional[ProgressCallback] = None,
    ) -> List[Dict[str, Any]]:
        if not force_refresh:
            cached = await self.db.get_group_cache(account_id)
            if cached:
                return cached

        client = self.accounts.clients.get(account_id)
        if not client:
            started = await self.accounts.start_account(account_id)
            if not started:
                raise RuntimeError("Account is offline or logged out. Re-login first.")
            client = self.accounts.clients[account_id]

        groups: List[Dict[str, Any]] = []
        scanned = 0
        max_dialogs = 200
        last_update = time.time()

        async for dialog in client.iter_dialogs(limit=max_dialogs):
            scanned += 1
            if dialog.is_group or dialog.is_channel:
                is_admin = False
                try:
                    perms = await client.get_permissions(dialog.entity, "me")
                    is_admin = bool(perms and (perms.is_admin or perms.is_creator))
                except Exception:
                    pass
                groups.append({
                    "group_id": int(dialog.id),
                    "title": str(dialog.name or "Group")[:80],
                    "access_hash": int(getattr(dialog.entity, "access_hash", 0) or 0),
                    "is_admin": is_admin,
                })
            if on_progress and (time.time() - last_update) >= 2.0:
                last_update = time.time()
                await on_progress(
                    f"Scanning groups...\n"
                    f"Dialogs: {scanned}/{max_dialogs} | Found: {len(groups)}\n"
                    f"{format_progress_bar(scanned, max_dialogs)}"
                )

        await self.db.save_group_cache(account_id, groups)
        return await self.db.get_group_cache(account_id)

    # --- Execute Full Tagging Campaign ---
    async def run_campaign(
        self,
        job_id: str,
        account_id: int,
        group_id: int,
        group_title: str,
        access_hash: int,
        options: Dict[str, Any],
        actor_id: int,
        on_progress: Optional[ProgressCallback] = None,
    ) -> Dict[str, Any]:
        from telethon.errors import FloodWaitError
        from telethon.tl.types import (
            ChannelParticipantsAdmins,
            InputPeerChannel,
            InputPeerChat,
            UserStatusEmpty,
            UserStatusLastMonth,
            UserStatusLastWeek,
            UserStatusOnline,
            UserStatusRecently,
        )

        self._active_jobs[job_id] = True
        media_path: Optional[str] = options.get("media_path")
        try:
            client = self.accounts.clients.get(account_id)
            if not client:
                if not await self.accounts.start_account(account_id):
                    raise RuntimeError("Account is offline or logged out.")
                client = self.accounts.clients[account_id]
            acc = await self.db.get_account(account_id) or {}

            # Resolve peer
            try:
                if str(group_id).startswith("-100"):
                    peer: Any = InputPeerChannel(channel_id=int(str(group_id)[4:]), access_hash=access_hash)
                elif group_id < 0:
                    peer = InputPeerChat(chat_id=abs(group_id))
                else:
                    peer = group_id
                target_group = await client.get_entity(peer)
            except Exception:
                await client.get_dialogs(limit=60)
                target_group = await client.get_entity(group_id)

            target_type = str(options.get("target_type", "active"))
            speed_mode = str(options.get("speed", "slow"))
            batch_size = max(1, min(25, int(options.get("batch_size", 5))))
            limit = max(1, min(2000, int(options.get("limit", 50))))
            emoji_mode = bool(options.get("emoji_mode", False))
            auto_pin = bool(options.get("auto_pin", False))
            auto_delete_mins = int(options.get("auto_delete_mins", 0))
            reply_to_msg_id: Optional[int] = options.get("reply_to_msg_id")
            msg_mode = str(options.get("msg_mode", "dynamic"))
            custom_text = str(options.get("message", "")).strip()
            topic_hint = str(options.get("topic_hint", "")).strip()
            delay_range = SPEED_MODES.get(speed_mode, (1.5, 6.0))

            # Collect target members (admins prioritized, skipping bots/deleted/anonymous)
            admin_members: List[Tuple[int, str]] = []
            admin_ids = set()
            try:
                admins = await client.get_participants(target_group, filter=ChannelParticipantsAdmins)
                for u in admins:
                    if should_skip_participant(u):
                        continue
                    if target_type == "contacts" and not getattr(u, "contact", False):
                        continue
                    admin_members.append((int(u.id), str(getattr(u, "first_name", "") or "member")))
                    admin_ids.add(int(u.id))
            except Exception:
                pass

            selected: List[Tuple[int, str]] = admin_members[:limit]
            if target_type != "admins" and len(selected) < limit:
                async for u in client.iter_participants(target_group):
                    if should_skip_participant(u):
                        continue
                    uid = int(u.id)
                    if uid in admin_ids:
                        continue
                    if target_type == "contacts" and not getattr(u, "contact", False):
                        continue
                    status_obj = getattr(u, "status", None)
                    if target_type == "active" and not isinstance(
                        status_obj, (UserStatusOnline, UserStatusRecently, UserStatusLastWeek)
                    ):
                        continue
                    if target_type == "zombies" and not isinstance(
                        status_obj, (UserStatusLastMonth, UserStatusEmpty)
                    ):
                        continue
                    selected.append((uid, str(getattr(u, "first_name", "") or "member")))
                    if len(selected) >= limit:
                        break

            if not selected:
                return {"tagged": 0, "stopped": False, "error": "Is filter ke hisaab se koi members nahi mile."}

            # Prepare message pool (AI Auto-Gen / Dynamic / Custom / Template)
            batches = chunk_members(selected, batch_size)
            ai_pool: List[str] = []
            if msg_mode == "ai_autogen":
                if on_progress:
                    await on_progress("APInex se fresh chulbule Hinglish lines generate ho rahe hain...")
                ai_pool = await self.ai_client.generate_tag_lines(
                    account_name=str(acc.get("display_name", "Friend")),
                    persona=str(acc.get("persona", "")),
                    group_title=group_title,
                    count=min(15, max(5, len(batches))),
                    topic_hint=topic_hint,
                )

            await self.backup.log(
                "#TAG_CAMPAIGN_START",
                actor_id,
                f"Account #{account_id} -> {group_title} ({group_id}) | Mode: {msg_mode} | "
                f"Target: {target_type} | Batch: {batch_size} | Limit: {len(selected)}",
            )

            sent_msg_ids: List[int] = []
            first_pinned = False
            tagged_count = 0
            stopped = False

            for idx, batch in enumerate(batches):
                if not self._active_jobs.get(job_id, False):
                    stopped = True
                    break

                if msg_mode == "ai_autogen" and ai_pool:
                    lead_text = ai_pool[idx % len(ai_pool)]
                elif msg_mode == "dynamic":
                    lead_text = random.choice(DYNAMIC_MESSAGES)
                else:
                    lead_text = custom_text or "Kya haal chaal sabke?"

                mentions = format_batch_mentions(batch, emoji_mode=emoji_mode)
                body = f"{lead_text}\n{mentions}" if len(batch) > 1 else f"{lead_text} {mentions}"
                delay_sec = round(random.uniform(delay_range[0], delay_range[1]), 2)
                sent_msg = None

                try:
                    async with client.action(target_group, "typing"):
                        await asyncio.sleep(min(delay_sec, 2.2))
                        if media_path and os.path.exists(media_path):
                            sent_msg = await client.send_file(
                                target_group, media_path, caption=body, reply_to=reply_to_msg_id
                            )
                        else:
                            sent_msg = await client.send_message(
                                target_group, body, reply_to=reply_to_msg_id
                            )
                    tagged_count += len(batch)
                except FloodWaitError as exc:
                    await self.backup.log("#FLOODWAIT_TAG", actor_id, f"Waiting {exc.seconds}s in {group_title}")
                    await asyncio.sleep(exc.seconds + 1)
                    try:
                        sent_msg = await client.send_message(target_group, body, reply_to=reply_to_msg_id)
                        tagged_count += len(batch)
                    except Exception:
                        pass
                except Exception as exc:
                    logger.warning("Tag batch error in %s: %s", group_id, exc)

                if sent_msg and hasattr(sent_msg, "id"):
                    sent_msg_ids.append(int(sent_msg.id))
                    if auto_pin and not first_pinned:
                        first_pinned = True
                        try:
                            await client.pin_message(target_group, sent_msg.id, notify=True)
                        except Exception:
                            pass

                if on_progress:
                    await on_progress(
                        f"Tagging in progress...\n"
                        f"Group: {group_title}\n"
                        f"{format_progress_bar(tagged_count, len(selected))}\n"
                        f"Tagged: {tagged_count}/{len(selected)} | Batch: {batch_size} | Delay: {delay_sec}s"
                    )

                if delay_sec > 2.2:
                    await asyncio.sleep(delay_sec - 2.2)

            if auto_delete_mins > 0 and sent_msg_ids:
                asyncio.create_task(self._delayed_delete(account_id, target_group, list(sent_msg_ids), auto_delete_mins))

            # Optional auto-enable Reply-Only AI listening on this group after tagging
            if options.get("auto_reply_only", True):
                await self.db.upsert_group_config(
                    account_id=account_id,
                    group_id=group_id,
                    group_title=group_title,
                    access_hash=access_hash,
                    ai_mode="reply_only",
                    enabled=1,
                )

            await self.backup.log(
                "#TAG_CAMPAIGN_DONE",
                actor_id,
                f"Account #{account_id} -> {group_title} | Tagged: {tagged_count} | Stopped: {stopped}",
            )
            return {"tagged": tagged_count, "total": len(selected), "stopped": stopped}
        finally:
            self._active_jobs.pop(job_id, None)
            if media_path and os.path.exists(media_path):
                try:
                    os.remove(media_path)
                except OSError:
                    pass

    async def _delayed_delete(self, account_id: int, target_group: Any, msg_ids: List[int], delay_mins: int) -> None:
        await asyncio.sleep(delay_mins * 60)
        client = self.accounts.clients.get(account_id)
        if not client or not msg_ids:
            return
        try:
            await client.delete_messages(target_group, msg_ids)
        except Exception as exc:
            logger.debug("Auto-delete tags failed: %s", exc)

    # --- Persistent Scheduled Campaigns ---
    async def restore_pending_schedules(self) -> int:
        pending = await self.db.list_pending_schedules()
        for sch in pending:
            self.start_schedule_task(sch)
        return len(pending)

    def start_schedule_task(self, schedule: Dict[str, Any]) -> None:
        sid = str(schedule["id"])
        existing = self._schedule_tasks.get(sid)
        if existing and not existing.done():
            existing.cancel()
        self._schedule_tasks[sid] = asyncio.create_task(self._schedule_runner(schedule))

    def cancel_schedule_task(self, schedule_id: str) -> None:
        task = self._schedule_tasks.pop(schedule_id, None)
        if task and not task.done():
            task.cancel()

    async def _schedule_runner(self, schedule: Dict[str, Any]) -> None:
        sid = str(schedule["id"])
        try:
            while True:
                pending = await self.db.list_pending_schedules()
                match = next((s for s in pending if s["id"] == sid), None)
                if not match:
                    return
                remaining = float(match["run_at"]) - time.time()
                if remaining <= 0:
                    break
                await asyncio.sleep(min(remaining, 15.0))

            await self.db.update_schedule_status(sid, "running")
            await self.run_campaign(
                job_id=f"sch_{sid}",
                account_id=int(match["account_id"]),
                group_id=int(match["group_id"]),
                group_title=str(match.get("group_title", "Group")),
                access_hash=int(match.get("access_hash", 0)),
                options=dict(match.get("payload") or {}),
                actor_id=int(match.get("created_by", 0)),
            )
            await self.db.update_schedule_status(sid, "completed")
        except asyncio.CancelledError:
            await self.db.update_schedule_status(sid, "cancelled")
        except Exception as exc:
            logger.exception("Scheduled tag error (%s): %s", sid, exc)
            await self.db.update_schedule_status(sid, "failed")
        finally:
            self._schedule_tasks.pop(sid, None)
