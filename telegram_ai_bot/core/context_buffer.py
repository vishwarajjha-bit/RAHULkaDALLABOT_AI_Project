"""Rolling chat context window, debouncer, cooldown tracker, and bot-to-bot loop guard."""

from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Deque, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class ContextMessage:
    """Compact representation of a group message stored in rolling memory."""

    msg_id: int
    sender_id: int
    sender_name: str
    text: str
    timestamp: float = field(default_factory=time.time)
    reply_to_msg_id: Optional[int] = None
    is_managed_account: bool = False
    reply_to_sender: str = ""
    reply_to_text: str = ""


class ContextBuffer:
    """Maintains separate rolling message histories per (account_id, group_id)."""

    def __init__(self, max_messages: int = 24) -> None:
        self.max_messages = max(4, max_messages)
        self._buffers: Dict[Tuple[int, int], Deque[ContextMessage]] = {}

    def add(self, account_id: int, group_id: int, msg: ContextMessage) -> None:
        key = (account_id, group_id)
        if key not in self._buffers:
            self._buffers[key] = deque(maxlen=self.max_messages)
        self._buffers[key].append(msg)

    def get(self, account_id: int, group_id: int, limit: Optional[int] = None) -> List[ContextMessage]:
        items = list(self._buffers.get((account_id, group_id), ()))
        if limit is not None and limit > 0:
            return items[-limit:]
        return items

    def get_thread(self, account_id: int, group_id: int, root_msg_id: int) -> List[ContextMessage]:
        """Return messages directly participating in a reply chain when available."""
        history = self.get(account_id, group_id)
        if not history:
            return []
        related_ids = {root_msg_id}
        by_id = {m.msg_id: m for m in history}
        # Walk up reply parents
        curr = by_id.get(root_msg_id)
        while curr and curr.reply_to_msg_id and curr.reply_to_msg_id not in related_ids:
            related_ids.add(curr.reply_to_msg_id)
            curr = by_id.get(curr.reply_to_msg_id)
        # Include recent follow-up replies to any id in chain
        for m in history:
            if m.reply_to_msg_id in related_ids:
                related_ids.add(m.msg_id)
        thread = [m for m in history if m.msg_id in related_ids]
        return thread if len(thread) >= 2 else history[-8:]

    def clear_group(self, account_id: int, group_id: int) -> None:
        self._buffers.pop((account_id, group_id), None)

    def clear_account(self, account_id: int) -> None:
        for key in list(self._buffers.keys()):
            if key[0] == account_id:
                del self._buffers[key]


class LoopGuard:
    """Prevents infinite persona-to-persona reply loops when multiple AI accounts share a group."""

    def __init__(self, max_consecutive_bot_replies: int = 2, reset_seconds: float = 120.0) -> None:
        self.max_consecutive = max(1, max_consecutive_bot_replies)
        self.reset_seconds = max(10.0, reset_seconds)
        self._state: Dict[int, Tuple[int, float]] = {}

    def record_human_message(self, group_id: int) -> None:
        self._state[group_id] = (0, time.time())

    def can_managed_account_reply(
        self,
        group_id: int,
        sender_is_managed: bool,
        now: Optional[float] = None,
    ) -> bool:
        if not sender_is_managed:
            return True
        ts = now if now is not None else time.time()
        count, last_ts = self._state.get(group_id, (0, 0.0))
        if ts - last_ts > self.reset_seconds:
            return True
        return count < self.max_consecutive

    def record_managed_reply(self, group_id: int, now: Optional[float] = None) -> None:
        ts = now if now is not None else time.time()
        count, last_ts = self._state.get(group_id, (0, 0.0))
        if ts - last_ts > self.reset_seconds:
            count = 0
        self._state[group_id] = (count + 1, ts)


class CooldownTracker:
    """Tracks per-key cooldown windows (e.g., DM auto-reply per user, group reply pacing)."""

    def __init__(self) -> None:
        self._last_event: Dict[Tuple[object, ...], float] = {}

    def is_ready(self, key: Tuple[object, ...], cooldown_seconds: float, now: Optional[float] = None) -> bool:
        ts = now if now is not None else time.time()
        last = self._last_event.get(key)
        if last is None:
            return True
        return (ts - last) >= cooldown_seconds

    def remaining_seconds(self, key: Tuple[object, ...], cooldown_seconds: float, now: Optional[float] = None) -> float:
        ts = now if now is not None else time.time()
        last = self._last_event.get(key)
        if last is None:
            return 0.0
        return max(0.0, cooldown_seconds - (ts - last))

    def mark(self, key: Tuple[object, ...], now: Optional[float] = None) -> None:
        self._last_event[key] = now if now is not None else time.time()

    def clear_prefix(self, prefix: object) -> None:
        for key in list(self._last_event.keys()):
            if key and key[0] == prefix:
                del self._last_event[key]

    def clear_dm(self, account_id: Optional[int] = None) -> int:
        """Clear DM cooldown locks (for one account or all accounts) so updated messages trigger immediately."""
        removed = 0
        for key in list(self._last_event.keys()):
            if key and key[0] == "dm":
                if account_id is None or (len(key) >= 2 and key[1] == account_id):
                    del self._last_event[key]
                    removed += 1
        return removed


FlushCallback = Callable[[Tuple[int, int], List[ContextMessage]], Awaitable[None]]


class MessageDebouncer:
    """Batches rapid bursts from 3-4+ people before invoking the AI engine (saves tokens!)."""

    def __init__(self, delay_seconds: float = 4.5) -> None:
        self.delay_seconds = max(0.5, delay_seconds)
        self._pending: Dict[Tuple[int, int], List[ContextMessage]] = {}
        self._tasks: Dict[Tuple[int, int], asyncio.Task[None]] = {}

    def schedule(
        self,
        account_id: int,
        group_id: int,
        msg: ContextMessage,
        on_flush: FlushCallback,
    ) -> None:
        key = (account_id, group_id)
        self._pending.setdefault(key, []).append(msg)
        existing = self._tasks.get(key)
        if existing and not existing.done():
            existing.cancel()
        self._tasks[key] = asyncio.create_task(self._wait_and_flush(key, on_flush))

    async def _wait_and_flush(self, key: Tuple[int, int], on_flush: FlushCallback) -> None:
        try:
            await asyncio.sleep(self.delay_seconds)
        except asyncio.CancelledError:
            return
        batch = self._pending.pop(key, [])
        self._tasks.pop(key, None)
        if batch:
            await on_flush(key, batch)

    def cancel_all(self) -> None:
        for task in self._tasks.values():
            if not task.done():
                task.cancel()
        self._tasks.clear()
        self._pending.clear()
