"""Persistent Telethon multi-account manager with AI listeners, typing realism, and DM auto-reply."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from config.constants import (
    DEFAULT_PERSONA_DESCRIPTION,
    MAX_TYPING_DELAY,
    MIN_TYPING_DELAY,
    SYSTEM_USER_IDS,
    TYPING_CHARS_PER_SEC,
)
from config.settings import Settings
from core.context_buffer import (
    ContextBuffer,
    ContextMessage,
    CooldownTracker,
    LoopGuard,
    MessageDebouncer,
)
from core.database import Database
from core.security import SessionCipher, mask_phone
from services.apinex_client import APInexClient
from services.backup_service import BackupService
from services.prompts import (
    clean_display_name,
    extract_self_introduced_name,
    find_matching_trigger_word,
    name_called_in_text,
)

logger = logging.getLogger(__name__)


def calculate_typing_delay(text: str) -> float:
    """Compute a realistic human phone-typing duration proportional to reply length."""
    chars = max(1, len((text or "").strip()))
    base = chars / TYPING_CHARS_PER_SEC
    jitter = random.uniform(-0.25, 0.55)
    return round(max(MIN_TYPING_DELAY, min(MAX_TYPING_DELAY, base + jitter)), 2)


class PendingLogin:
    """Holds transient in-memory state during Phone -> Numpad OTP -> 2FA login."""

    def __init__(self, client: Any, phone: str, phone_code_hash: str) -> None:
        self.client = client
        self.phone = phone
        self.phone_code_hash = phone_code_hash
        self.otp_buffer = ""
        self.created_at = time.time()


class AccountManager:
    """Manages multiple persistent Telethon userbot sessions inside one asyncio loop."""

    def __init__(
        self,
        settings: Settings,
        db: Database,
        cipher: SessionCipher,
        ai_client: APInexClient,
        backup_service: BackupService,
    ) -> None:
        self.settings = settings
        self.db = db
        self.cipher = cipher
        self.ai_client = ai_client
        self.backup = backup_service

        self.clients: Dict[int, Any] = {}           # local account_id -> TelegramClient
        self.account_tg_ids: Dict[int, int] = {}    # local account_id -> Telegram user ID
        self.managed_tg_ids: Set[int] = set()       # all managed Telegram user IDs
        self.pending_logins: Dict[int, PendingLogin] = {}  # admin_id -> PendingLogin
        self.global_paused: bool = False

        self.context_buffer = ContextBuffer(max_messages=24)
        self.loop_guard = LoopGuard(max_consecutive_bot_replies=settings.default_max_bot_exchanges)
        self.cooldowns = CooldownTracker()
        self.debouncer = MessageDebouncer(delay_seconds=settings.default_debounce_seconds)
        self._pending_triggers: Dict[Tuple[int, int], str] = {}

    # --- Startup & Shutdown ---
    async def start_all(self) -> int:
        paused_raw = await self.db.get_setting("global_paused", "0")
        self.global_paused = paused_raw == "1"
        accounts = await self.db.list_accounts()
        started = 0
        for acc in accounts:
            if not acc.get("is_active"):
                continue
            ok = await self.start_account(int(acc["id"]))
            if ok:
                started += 1
        return started

    async def stop_all(self) -> None:
        self.debouncer.cancel_all()
        for admin_id in list(self.pending_logins.keys()):
            await self.cancel_login(admin_id)
        for account_id in list(self.clients.keys()):
            await self.stop_account(account_id)

    async def start_account(self, account_id: int) -> bool:
        from telethon import TelegramClient, events
        from telethon.sessions import StringSession

        if account_id in self.clients:
            return True
        acc = await self.db.get_account(account_id)
        if not acc:
            return False

        try:
            sess_str = self.cipher.decrypt(str(acc["encrypted_session"]))
            client = TelegramClient(StringSession(sess_str), self.settings.api_id, self.settings.api_hash)
            await client.connect()
            if not await client.is_user_authorized():
                await client.disconnect()
                await self.db.update_account(account_id, status="logged_out", last_error="Session expired/revoked")
                return False

            me = await client.get_me()
            tg_uid = int(me.id)
            fresh_name = f"{getattr(me, 'first_name', '') or ''} {getattr(me, 'last_name', '') or ''}".strip() or str(acc.get("display_name") or "Account")
            fresh_username = f"@{me.username}" if getattr(me, "username", None) else ""
            self.clients[account_id] = client
            self.account_tg_ids[account_id] = tg_uid
            self.managed_tg_ids.add(tg_uid)

            @client.on(events.NewMessage(incoming=True))
            async def _on_incoming(event: Any) -> None:
                await self._handle_incoming_message(account_id, client, event)

            await self.db.update_account(
                account_id,
                display_name=fresh_name,
                username=fresh_username,
                status="online",
                last_error="",
            )
            logger.info("Started account #%s (%s | %s)", account_id, fresh_name, fresh_username or "no-username")
            return True
        except Exception as exc:
            logger.warning("Failed to start account #%s: %s", account_id, exc)
            await self.db.update_account(account_id, status="error", last_error=str(exc)[:200])
            return False

    async def stop_account(self, account_id: int) -> None:
        client = self.clients.pop(account_id, None)
        tg_uid = self.account_tg_ids.pop(account_id, None)
        if tg_uid:
            self.managed_tg_ids.discard(tg_uid)
        self.context_buffer.clear_account(account_id)
        if client:
            try:
                await client.disconnect()
            except Exception:
                pass

    # --- Multi-Step Login Flow (Phone -> Virtual Numpad OTP -> 2FA without saving password!) ---
    async def begin_login(self, admin_id: int, phone: str) -> None:
        from telethon import TelegramClient
        from telethon.sessions import StringSession

        await self.cancel_login(admin_id)
        clean_phone = phone.strip().replace(" ", "")
        client = TelegramClient(StringSession(), self.settings.api_id, self.settings.api_hash)
        await client.connect()
        try:
            sent = await client.send_code_request(clean_phone)
            self.pending_logins[admin_id] = PendingLogin(client, clean_phone, sent.phone_code_hash)
        except Exception:
            await client.disconnect()
            raise

    async def submit_otp(self, admin_id: int, otp: str) -> Tuple[str, Optional[int]]:
        """Return ('success', account_id) or ('needs_2fa', None)."""
        from telethon.errors import SessionPasswordNeededError

        pending = self.pending_logins.get(admin_id)
        if not pending:
            raise RuntimeError("Login session expired. Start again.")
        try:
            await pending.client.sign_in(
                phone=pending.phone,
                code=otp.strip(),
                phone_code_hash=pending.phone_code_hash,
            )
        except SessionPasswordNeededError:
            return ("needs_2fa", None)

        account_id = await self._finalize_login(admin_id, pending)
        return ("success", account_id)

    async def submit_2fa_password(self, admin_id: int, password: str) -> int:
        """Verify 2FA once in memory and NEVER store or log the password."""
        pending = self.pending_logins.get(admin_id)
        if not pending:
            raise RuntimeError("Login session expired. Start again.")
        await pending.client.sign_in(password=password)
        return await self._finalize_login(admin_id, pending)

    async def _finalize_login(self, admin_id: int, pending: PendingLogin) -> int:
        me = await pending.client.get_me()
        session_str = pending.client.session.save()
        encrypted = self.cipher.encrypt(session_str)
        display_name = f"{getattr(me, 'first_name', '') or ''} {getattr(me, 'last_name', '') or ''}".strip() or "Account"
        username = f"@{me.username}" if getattr(me, "username", None) else ""
        masked = mask_phone(pending.phone)

        account_id = await self.db.upsert_account(
            tg_user_id=int(me.id),
            display_name=display_name,
            username=username,
            phone_masked=masked,
            encrypted_session=encrypted,
            persona=DEFAULT_PERSONA_DESCRIPTION,
            dm_cooldown_hours=self.settings.default_dm_cooldown_hours,
        )
        await pending.client.disconnect()
        self.pending_logins.pop(admin_id, None)

        await self.start_account(account_id)
        await self.backup.log(
            "#ACCOUNT_LOGIN",
            admin_id,
            f"Added/updated account #{account_id} ({display_name}, {masked}). 2FA not stored.",
        )
        return account_id

    async def cancel_login(self, admin_id: int) -> None:
        pending = self.pending_logins.pop(admin_id, None)
        if pending:
            try:
                await pending.client.disconnect()
            except Exception:
                pass

    # --- Global Pause ---
    async def set_global_paused(self, paused: bool) -> None:
        self.global_paused = paused
        await self.db.set_setting("global_paused", "1" if paused else "0")

    def clear_dm_cooldowns(self, account_id: Optional[int] = None) -> int:
        """Reset DM auto-reply cooldowns so newly updated custom/global messages trigger right away."""
        return self.cooldowns.clear_dm(account_id)

    # --- Group Event Handling & DM Auto-Reply ---
    async def _handle_incoming_message(self, account_id: int, client: Any, event: Any) -> None:
        if self.global_paused:
            logger.info("Skip msg (acc #%s): global_paused is ON", account_id)
            return
        acc = await self.db.get_account(account_id)
        if not acc or not acc.get("is_active"):
            logger.info("Skip msg (acc #%s): account inactive/missing", account_id)
            return

        my_tg_id = self.account_tg_ids.get(account_id, 0)
        raw_sender_id = getattr(event, "sender_id", None)
        sender_id = int(raw_sender_id or 0)
        if sender_id in SYSTEM_USER_IDS:
            return
        if sender_id and sender_id == my_tg_id:
            return

        chat_key = int(event.chat_id)
        text = (event.raw_text or "").strip()
        sender_name = "Member"
        sender_username = ""
        tg_clean_name = ""
        if sender_id != 0:
            try:
                sender = await event.get_sender()
                if getattr(sender, "bot", False) or getattr(sender, "deleted", False):
                    return
                first = getattr(sender, "first_name", None) or ""
                last = getattr(sender, "last_name", None) or ""
                title = getattr(sender, "title", None) or ""
                sender_username = getattr(sender, "username", None) or ""
                raw_full = f"{first} {last}".strip() or title
                tg_clean_name = clean_display_name(raw_full, username=sender_username, fallback="Member")
            except Exception:
                tg_clean_name = "Member"

            # Save or load remembered name against (chat_id, user_id) so future replies never confuse people
            intro_name = extract_self_introduced_name(text) if text else None
            if intro_name:
                await self.db.upsert_known_user(
                    chat_id=chat_key,
                    user_id=sender_id,
                    saved_name=intro_name,
                    username=sender_username,
                    tg_display_name=tg_clean_name,
                )
                logger.info(
                    "Remembered user name (chat=%s, uid=%s): %r",
                    chat_key,
                    sender_id,
                    intro_name,
                )
                sender_name = intro_name
            else:
                known = await self.db.get_known_user(chat_key, sender_id)
                if known and (known.get("saved_name") or "").strip():
                    sender_name = str(known["saved_name"]).strip()
                else:
                    sender_name = tg_clean_name or "Member"
                # Keep TG display name / username synced passively
                await self.db.upsert_known_user(
                    chat_id=chat_key,
                    user_id=sender_id,
                    username=sender_username,
                    tg_display_name=tg_clean_name,
                )
        else:
            # Allow anonymous group admins to trigger replies instead of dropping silently
            sender_name = "Admin"

        if event.is_private:
            if getattr(event, "out", False):
                return
            await self._handle_dm(account_id, acc, client, event, sender_id, sender_name=sender_name)
            return

        if not (event.is_group or event.is_channel):
            return

        if not text:
            return

        group_id = int(event.chat_id)
        gc = await self.db.get_group_config(account_id, group_id)
        if not gc or not gc.get("enabled"):
            logger.info(
                "Skip group msg (acc #%s, grp %s): group not enabled in Manage Groups",
                account_id,
                group_id,
            )
            return

        ai_mode = str(gc.get("ai_mode", "reply_only"))
        if ai_mode == "paused":
            logger.info("Skip group msg (acc #%s, grp %s): ai_mode=paused", account_id, group_id)
            return

        reply_to_msg_id = event.reply_to_msg_id if getattr(event, "is_reply", False) else None
        is_managed_sender = bool(sender_id and sender_id in self.managed_tg_ids)
        if not is_managed_sender:
            self.loop_guard.record_human_message(group_id)

        self_clean_name = clean_display_name(
            str(acc.get("display_name", "")),
            username=str(acc.get("username", "")),
            fallback="",
        )
        is_reply_to_me = False
        reply_to_sender = ""
        reply_to_text = ""
        if reply_to_msg_id:
            try:
                replied = await event.get_reply_message()
                if replied:
                    replied_sender_id = int(getattr(replied, "sender_id", 0) or 0)
                    raw_r_text = (getattr(replied, "raw_text", None) or "").strip()
                    reply_to_text = raw_r_text[:140] if raw_r_text else "[photo/sticker/media]"
                    if bool(getattr(replied, "out", False)) or (my_tg_id and replied_sender_id == my_tg_id):
                        is_reply_to_me = True
                        reply_to_sender = f"YOUR ({self_clean_name or 'you'})"
                    else:
                        r_sender = await replied.get_sender()
                        if r_sender is not None:
                            r_first = getattr(r_sender, "first_name", None) or ""
                            r_last = getattr(r_sender, "last_name", None) or ""
                            r_title = getattr(r_sender, "title", None) or ""
                            r_uname = getattr(r_sender, "username", None) or ""
                            r_raw = f"{r_first} {r_last}".strip() or r_title
                            r_clean = clean_display_name(r_raw, username=r_uname, fallback="Someone")
                            if replied_sender_id:
                                known_r = await self.db.get_known_user(group_id, replied_sender_id)
                                if known_r and (known_r.get("saved_name") or "").strip():
                                    r_clean = str(known_r["saved_name"]).strip()
                            if self_clean_name and r_clean.lower() == self_clean_name.lower():
                                tag = f"@{r_uname}" if r_uname else "another user, NOT you"
                                reply_to_sender = f"{r_clean} ({tag})"
                            elif r_uname:
                                reply_to_sender = f"{r_clean} (@{r_uname})"
                            else:
                                reply_to_sender = r_clean
                        else:
                            reply_to_sender = "Someone"
            except Exception as exc:
                logger.warning("get_reply_message failed (acc #%s, grp %s): %s", account_id, group_id, exc)

        ctx_msg = ContextMessage(
            msg_id=int(event.id),
            sender_id=sender_id,
            sender_name=sender_name,
            text=text,
            reply_to_msg_id=reply_to_msg_id,
            is_managed_account=is_managed_sender,
            reply_to_sender=reply_to_sender,
            reply_to_text=reply_to_text,
        )
        self.context_buffer.add(account_id, group_id, ctx_msg)

        # Prevent infinite AI-to-AI reply loops
        if not self.loop_guard.can_managed_account_reply(group_id, is_managed_sender):
            logger.info("Skip group msg (acc #%s, grp %s): loop_guard blocked", account_id, group_id)
            return

        # Determine if this message directly targets this account (reply, @mention, name call, or saved trigger word)
        is_mentioned = bool(getattr(event, "mentioned", False))
        is_name_called = name_called_in_text(text, self_clean_name, str(acc.get("username", "")))
        trigger_rows = await self.db.list_trigger_words()
        matched_trigger = find_matching_trigger_word(text, [str(r["word"]) for r in trigger_rows]) or ""
        is_targeted = is_reply_to_me or is_mentioned or is_name_called or bool(matched_trigger)

        if ai_mode == "reply_only":
            if not is_targeted:
                logger.info(
                    "Skip group msg (acc #%s, grp %s): reply_only mode (is_reply_to_me=%s, is_mentioned=%s, name_called=%s, trigger=None, reply_to=%s)",
                    account_id,
                    group_id,
                    is_reply_to_me,
                    is_mentioned,
                    is_name_called,
                    reply_to_msg_id,
                )
                return
        elif ai_mode == "active":
            prob = float(gc.get("reply_probability", 0.35))
            if not is_targeted and random.random() > prob:
                return

        cooldown_sec = int(gc.get("cooldown_seconds", 20))
        if not is_targeted and not self.cooldowns.is_ready((account_id, group_id), cooldown_sec):
            logger.info("Skip group msg (acc #%s, grp %s): cooldown active", account_id, group_id)
            return

        if not self.ai_client.is_configured:
            logger.warning(
                "Cannot reply (acc #%s, grp %s): APINEX_API_KEY is missing or placeholder in .env!",
                account_id,
                group_id,
            )
            return

        if matched_trigger:
            self._pending_triggers[(account_id, group_id)] = matched_trigger

        logger.info(
            "Queued AI reply (acc #%s, grp %s, from=%s, mode=%s, reply=%s, mention=%s, name=%s, trigger=%r): %r",
            account_id,
            group_id,
            sender_name,
            ai_mode,
            is_reply_to_me,
            is_mentioned,
            is_name_called,
            matched_trigger or None,
            text[:80],
        )

        # Remember if ANY message in this burst directly targeted us
        target_flag = is_targeted or bool(self._pending_triggers.get((account_id, group_id)))
        self.debouncer.schedule(
            account_id,
            group_id,
            ctx_msg,
            lambda key, batch, tf=target_flag: self._flush_group_reply(key[0], key[1], batch, client, gc, acc, tf),
        )

    async def _flush_group_reply(
        self,
        account_id: int,
        group_id: int,
        batch: List[ContextMessage],
        client: Any,
        gc: Dict[str, Any],
        acc: Dict[str, Any],
        is_reply_to_me: bool,
    ) -> None:
        from telethon.errors import FloodWaitError

        if self.global_paused:
            logger.info("Flush aborted (acc #%s, grp %s): global_paused", account_id, group_id)
            return
        if not self.ai_client.is_configured:
            logger.warning("Flush aborted (acc #%s, grp %s): APINEX_API_KEY not configured", account_id, group_id)
            return
        last_msg = batch[-1]
        matched_trigger = self._pending_triggers.pop((account_id, group_id), "")
        ai_mode = str(gc.get("ai_mode", "reply_only"))
        effective_mode = "reply_only" if matched_trigger else ai_mode
        history = (
            self.context_buffer.get_thread(account_id, group_id, last_msg.msg_id)
            if effective_mode == "reply_only"
            else self.context_buffer.get(account_id, group_id, limit=18)
        )
        my_tg_id = self.account_tg_ids.get(account_id, 0)
        try:
            # Natural human read/think pause before starting 'typing...'
            await asyncio.sleep(random.uniform(0.9, 1.8))
            started_at = time.monotonic()
            # Show 'typing...' while the AI generates AND finishes realistic typing duration
            async with client.action(group_id, "typing"):
                reply_text = await self.ai_client.generate_group_reply(
                    account_name=str(acc.get("display_name", "Friend")),
                    persona=str(acc.get("persona", "")),
                    history=history,
                    group_title=str(gc.get("group_title", "")),
                    emoji_level=str(acc.get("emoji_level", "medium")),
                    mode=effective_mode,
                    my_tg_id=my_tg_id,
                    account_username=str(acc.get("username", "")),
                    trigger_word=matched_trigger,
                )
                if not reply_text or reply_text == "[SKIP]":
                    logger.info("AI returned empty/[SKIP] (acc #%s, grp %s)", account_id, group_id)
                    return

                elapsed = time.monotonic() - started_at
                target_delay = calculate_typing_delay(reply_text)
                remaining = max(0.0, target_delay - elapsed)
                if remaining > 0.05:
                    await asyncio.sleep(remaining)
                sent = await client.send_message(
                    group_id,
                    reply_text,
                    reply_to=last_msg.msg_id if (is_reply_to_me or bool(matched_trigger) or ai_mode == "reply_only") else None,
                )

            total_ms = int((time.monotonic() - started_at) * 1000)
            logger.info("Sent AI reply (acc #%s, grp %s, %dms): %r", account_id, group_id, total_ms, reply_text[:80])
            self.cooldowns.mark((account_id, group_id))
            self.loop_guard.record_managed_reply(group_id)
            self.context_buffer.add(
                account_id,
                group_id,
                ContextMessage(
                    msg_id=int(getattr(sent, "id", 0)),
                    sender_id=self.account_tg_ids.get(account_id, 0),
                    sender_name=str(acc.get("display_name", "Me")),
                    text=reply_text,
                    reply_to_msg_id=last_msg.msg_id,
                    is_managed_account=True,
                ),
            )
        except FloodWaitError as exc:
            await self.db.update_account(account_id, status="floodwait", last_error=f"Wait {exc.seconds}s")
            await self.backup.log("#FLOODWAIT", account_id, f"Group {group_id}: FloodWait {exc.seconds}s")
        except Exception as exc:
            logger.warning("Group reply error (acc #%s, grp %s): %s", account_id, group_id, exc)

    async def _handle_dm(
        self,
        account_id: int,
        acc: Dict[str, Any],
        client: Any,
        event: Any,
        sender_id: int,
        sender_name: str = "Friend",
    ) -> None:
        from telethon.errors import FloodWaitError

        if not acc.get("dm_enabled"):
            logger.info("Skip DM (acc #%s, from %s): dm_enabled is OFF", account_id, sender_id)
            return
        custom = str(acc.get("dm_custom_reply") or "").strip()
        global_reply = await self.db.get_setting("global_dm_reply", self.settings.default_global_dm_reply)
        reply_text = custom or (global_reply or "").strip()
        if not reply_text:
            logger.info("Skip DM (acc #%s, from %s): reply text is empty", account_id, sender_id)
            return

        # Support optional {name} placeholder cleanly without risking format() errors
        first_name = (sender_name or "Friend").strip().split()[0]
        reply_text = reply_text.replace("{name}", first_name)

        raw_cd = acc.get("dm_cooldown_hours")
        cd_hours = self.settings.default_dm_cooldown_hours if raw_cd is None else max(0, int(raw_cd))
        cd_key = ("dm", account_id, sender_id)
        if cd_hours > 0 and not self.cooldowns.is_ready(cd_key, cd_hours * 3600):
            rem = int(self.cooldowns.remaining_seconds(cd_key, cd_hours * 3600))
            logger.info(
                "Skip DM (acc #%s, from %s): cooldown active (%ds left of %dh window)",
                account_id,
                sender_id,
                rem,
                cd_hours,
            )
            return

        try:
            delay = min(4.0, calculate_typing_delay(reply_text))
            async with client.action(sender_id, "typing"):
                await asyncio.sleep(delay)
                await client.send_message(
                    sender_id,
                    reply_text,
                    reply_to=getattr(event, "id", None) or None,
                )
            if cd_hours > 0:
                self.cooldowns.mark(cd_key)
            logger.info(
                "Sent %s DM reply (acc #%s, to %s, cd=%dh): %r",
                "custom" if custom else "global",
                account_id,
                sender_id,
                cd_hours,
                reply_text[:60],
            )
        except FloodWaitError as exc:
            await self.backup.log("#FLOODWAIT_DM", account_id, f"DM {sender_id}: FloodWait {exc.seconds}s")
        except Exception as exc:
            logger.warning("DM auto-reply error (acc #%s, to %s): %s", account_id, sender_id, exc)
