"""Main entry point for the Telegram Multi-Account AI Controller Bot."""

from __future__ import annotations

import asyncio
import logging
import signal
import sys

from config.settings import load_settings
from core.database import Database
from core.security import SessionCipher
from engine.account_manager import AccountManager
from engine.tagger import TaggingEngine
from handlers.context import AppContext
from handlers.dashboard import Router
from services.apinex_client import APInexClient
from services.backup_service import BackupService
from services.bot_api import BotAPI
from services.emoji_pack import EmojiRegistry

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
# Silence httpx/httpcore INFO logs so full Telegram Bot API URLs (with bot token) never appear in journalctl
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger("main")


async def run_bot() -> None:
    settings = load_settings()
    errors = settings.validate_for_runtime()
    if errors:
        logger.error("Configuration errors in .env:")
        for err in errors:
            logger.error("  - %s", err)
        logger.error("Copy .env.example to .env and fill in valid credentials before running.")
        sys.exit(1)

    db = Database(settings.database_path)
    await db.connect()

    cipher = SessionCipher(settings.encryption_key)
    bot_api = BotAPI(settings.bot_token)
    ai_client = APInexClient(
        base_url=settings.normalized_base_url,
        api_key=settings.apinex_api_key,
        model=settings.apinex_model,
        tag_model=settings.effective_tag_model,
    )
    backup = BackupService(db=db, bot_api=bot_api, default_log_channel=settings.log_channel_id)
    account_manager = AccountManager(
        settings=settings, db=db, cipher=cipher, ai_client=ai_client, backup_service=backup
    )
    tagger = TaggingEngine(db=db, account_manager=account_manager, ai_client=ai_client, backup=backup)
    emojis = EmojiRegistry(db=db, default_packs=settings.premium_emoji_packs)
    await emojis.load()
    if settings.welcome_sticker_id and not emojis.welcome_sticker_id:
        emojis.welcome_sticker_id = settings.welcome_sticker_id
    if settings.done_sticker_id and not emojis.done_sticker_id:
        emojis.done_sticker_id = settings.done_sticker_id
    for pack_slug in settings.premium_emoji_packs:
        try:
            sset = await bot_api.get_sticker_set(pack_slug)
            pairs = [
                (str(st.get("emoji") or "✨"), str(st["custom_emoji_id"]))
                for st in (sset.get("stickers") or [])
                if st.get("custom_emoji_id")
            ]
            if pairs:
                stats = emojis.add_pairs(pairs)
                logger.info(
                    "Loaded %d custom emojis from '%s' (%d semantically matched to UI slots)",
                    stats["added"],
                    pack_slug,
                    stats["matched_slots"],
                )
        except Exception as exc:
            logger.warning("Could not load premium emoji pack '%s': %s", pack_slug, exc)
    await emojis.save()

    ctx = AppContext(
        settings=settings,
        db=db,
        cipher=cipher,
        bot=bot_api,
        ai=ai_client,
        backup=backup,
        accounts=account_manager,
        tagger=tagger,
        emojis=emojis,
    )
    router = Router(ctx)

    started = await account_manager.start_all()
    restored_sch = await tagger.restore_pending_schedules()
    await backup.start_auto_backup_loop(settings.super_owner_id)
    logger.info("Bot ready! Active userbot accounts: %d | Restored schedules: %d", started, restored_sch)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    poll_task = asyncio.create_task(bot_api.run_polling(router.handle_update))
    await stop_event.wait()

    logger.info("Shutting down gracefully...")
    poll_task.cancel()
    await backup.stop()
    await account_manager.stop_all()
    await ai_client.close()
    await bot_api.close()
    await db.close()


if __name__ == "__main__":
    asyncio.run(run_bot())
