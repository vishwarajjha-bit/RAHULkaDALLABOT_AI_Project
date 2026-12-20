"""Safe dual backup & restore service (JSON state + password-free readable TXT report)."""

from __future__ import annotations

import asyncio
import datetime
import json
import logging
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional

from core.database import Database
from .bot_api import BotAPI

logger = logging.getLogger(__name__)


def format_readable_report(snapshot: Dict[str, Any]) -> str:
    """Create a human-readable status report WITHOUT passwords or raw session strings."""
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    accounts = snapshot.get("accounts", [])
    groups = snapshot.get("group_configs", [])
    sub_admins = snapshot.get("sub_admins", [])
    lines = [
        "====================================================",
        "    TELEGRAM AI BOT — READABLE STATUS REPORT",
        "    (Passwords & raw sessions intentionally omitted)",
        "====================================================",
        f"Generated On      : {now_str}",
        f"Managed Accounts  : {len(accounts)}",
        f"Assigned Groups   : {len(groups)}",
        f"Sub-Admins        : {len(sub_admins)}",
        "",
        "--- ACCOUNTS ---",
    ]
    for acc in accounts:
        lines.append(
            f"[{acc.get('id')}] {acc.get('display_name')} ({acc.get('username') or 'no-username'}) | "
            f"Phone: {acc.get('phone_masked')} | Status: {acc.get('status')} | "
            f"Active: {'YES' if acc.get('is_active') else 'NO'} | DM Auto-Reply: {'ON' if acc.get('dm_enabled') else 'OFF'}"
        )
    lines.extend(["", "--- GROUP ASSIGNMENTS ---"])
    for gc in groups:
        lines.append(
            f"• Account #{gc.get('account_id')} -> {gc.get('group_title')} [{gc.get('group_id')}] | "
            f"Mode: {gc.get('ai_mode')} | Enabled: {'YES' if gc.get('enabled') else 'NO'}"
        )
    return "\n".join(lines) + "\n"


class BackupService:
    """Handles audit logging to Telegram Log Channel, manual backups, and auto-backup loop."""

    def __init__(self, db: Database, bot_api: BotAPI, default_log_channel: Optional[int] = None) -> None:
        self.db = db
        self.bot_api = bot_api
        self.default_log_channel = default_log_channel
        self._loop_task: Optional[asyncio.Task[None]] = None

    async def get_log_channel(self) -> Optional[int]:
        raw = await self.db.get_setting("log_channel_id", "")
        if raw and (raw.isdigit() or (raw.startswith("-") and raw[1:].isdigit())):
            return int(raw)
        return self.default_log_channel

    async def log(self, tag: str, actor_id: int, details: str) -> None:
        await self.db.add_audit_log(tag, actor_id, details)
        ch_id = await self.get_log_channel()
        if not ch_id:
            return
        ts = datetime.datetime.now().strftime("%b %d %H:%M:%S")
        msg = (
            f"<b>{tag}</b>\n"
            f"• Actor: <code>{actor_id}</code>\n"
            f"• Details: {details}\n"
            f"• Time: <code>{ts}</code>"
        )
        try:
            await self.bot_api.send_message(ch_id, msg, parse_mode="HTML")
        except Exception as exc:
            logger.debug("Log channel send failed: %s", exc)

    async def send_dual_backup(self, target_chat_id: int, prefix: str = "Dual Backup") -> None:
        snapshot = await self.db.export_snapshot(include_sessions=True)
        report_snapshot = await self.db.export_snapshot(include_sessions=False)
        report_text = format_readable_report(report_snapshot)

        with tempfile.TemporaryDirectory() as tmpdir:
            report_path = Path(tmpdir) / "Bot_Status_Report.txt"
            json_path = Path(tmpdir) / "bot_backup_state.json"
            report_path.write_text(report_text, encoding="utf-8")
            json_path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")

            await self.bot_api.send_document(
                target_chat_id,
                str(report_path),
                caption=f"<b>{prefix} (1/2)</b> — Readable Status Report (no passwords/raw sessions).",
            )
            await self.bot_api.send_document(
                target_chat_id,
                str(json_path),
                caption=f"<b>{prefix} (2/2)</b> — Encrypted JSON State Backup (use Revive/Restore to import).",
            )

    async def start_auto_backup_loop(self, fallback_owner_id: Optional[int]) -> None:
        if self._loop_task and not self._loop_task.done():
            return
        self._loop_task = asyncio.create_task(self._auto_backup_runner(fallback_owner_id))

    async def stop(self) -> None:
        if self._loop_task and not self._loop_task.done():
            self._loop_task.cancel()

    async def _auto_backup_runner(self, fallback_owner_id: Optional[int]) -> None:
        last_sent = time.time()
        while True:
            try:
                await asyncio.sleep(30)
                raw = await self.db.get_setting("backup_interval_mins", "0")
                interval_mins = int(raw or 0)
                if interval_mins <= 0:
                    continue
                if time.time() - last_sent >= interval_mins * 60:
                    last_sent = time.time()
                    target = await self.get_log_channel() or fallback_owner_id
                    if target:
                        await self.send_dual_backup(target, prefix=f"Auto-Backup ({interval_mins}m)")
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("Auto-backup loop error: %s", exc)
