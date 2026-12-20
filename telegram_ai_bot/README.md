# Telegram Multi-Account AI Controller Bot (APInex Edition)

Modular Python bot combining:
- **Official Bot API 10.1+ Admin Controller** — Rich block dashboards (`sendRichMessage` with HTML fallback), native RGB colored inline buttons, and smooth word-by-word `/start` streaming reveal (`sendMessageDraft` with progressive edit fallback).
- **Persistent Multi-Account Userbot Pool (Telethon MTProto)** — Phone -> Virtual Numpad OTP -> 2FA login (secret chat messages auto-deleted, **2FA password never saved**, sessions encrypted with Fernet).
- **APInex AI Engine** — OpenAI-compatible async gateway (`https://api.apinex.bond/v1/chat/completions`) generating short, chulbule, natural Hinglish group replies + fresh **AI Auto-Gen** tag lines.
- **Full Group Revival & Tagging Engine** — Cached group scanner, Templates, 100+ Dynamic lines, Custom text, Media+Caption, AI Auto-Gen, target filters (All/Active/Zombies/Contacts/Admins), multi-tag batching (1–25), Emoji Ghost Mode, smart delays + live `typing...`, Auto-Pin, Auto-Delete (1m/5m), Reply-to-Post, Stop button, and persistent Schedule Tagging.
- **Smart Group Modes & DM Auto-Reply** — Per-group `reply_only` (default after tagging), `active`, or `paused` modes, multi-user message debouncing, bot-to-bot loop guard, and custom/global DM auto-reply with per-user cooldown.

> **Transparency Note:** Put `AI controlled account` in each managed account's Telegram bio. The prompt keeps replies casual, playful, and short without robotic disclaimers, while staying honest when directly asked whether the account is AI.

## Folder Structure

```
telegram_ai_bot/
├── .env.example
├── .gitignore
├── requirements.txt
├── main.py
├── config/
│   ├── settings.py         # Typed .env loader & validation
│   └── constants.py        # 100+ Dynamic Hinglish lines, emojis, templates, speeds
├── core/
│   ├── security.py         # Fernet session cipher, phone masking, ACL checks
│   ├── database.py         # Async SQLite (accounts, group_configs, schedules, logs)
│   └── context_buffer.py   # Rolling memory, debouncer, cooldowns, loop guard
├── services/
│   ├── apinex_client.py    # Async APInex OpenAI-compatible client
│   ├── prompts.py          # Chulbula Hinglish persona & tag-gen prompt builder
│   ├── bot_api.py          # Bot API 10.1+ Rich Messages, Draft streaming, RGB buttons
│   └── backup_service.py   # Safe dual backup (JSON + password-free TXT) & Log channel
├── engine/
│   ├── account_manager.py  # Persistent Telethon clients, typing delay, DM reply
│   └── tagger.py           # Full tagging engine + AI auto-gen + schedules
├── handlers/
│   ├── context.py          # Shared runtime container
│   ├── keyboards.py        # RGB inline keyboards & Virtual Numpad
│   ├── dashboard.py        # /start streaming reveal, global controls, sub-admins
│   ├── accounts_ui.py      # Account login, persona, groups, DM UI
│   └── tagger_ui.py        # Tagging wizard & schedule manager UI
└── tests/
    └── test_core.py        # Pure Python unit test suite
```

## Quick Setup (Local PC / VPS / Railway / Render)

1. **Create a fresh Bot Token** via `@BotFather` (revoke any previously leaked token).
2. **Get `API_ID` & `API_HASH`** from https://my.telegram.org.
3. **Install dependencies** inside `telegram_ai_bot/`:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
4. **Configure `.env`:**
   ```bash
   cp .env.example .env
   ```
   Fill in `BOT_TOKEN`, `API_ID`, `API_HASH`, `ADMIN_IDS`, `APINEX_API_KEY`, and generate `SESSION_ENCRYPTION_KEY`:
   ```bash
   python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
5. **Run unit tests:**
   ```bash
   python3 -m unittest discover -s tests -v
   ```
6. **Start the bot:**
   ```bash
   python3 main.py
   ```
   Send `/start` to your bot from an admin Telegram account listed in `ADMIN_IDS`.

## Premium Custom Emojis & Stickers
- Har button, Rich Message header, table metric, aur `/start` screen pe vibrant emojis already set hain.
- **Real Premium Custom Emojis (`icon_custom_emoji_id` + `<tg-emoji>`):** Admin Panel → **Emojis & Stickers** me jaake koi bhi `https://t.me/addemoji/...` pack link, message full of custom emojis, ya Welcome/Tag-Done sticker bhej dein—bot real IDs auto-import karke poore bot pe laga dega. *(Note: Telegram rules ke mutabiq bot custom emojis render karne ke liye owner ka Premium/Fragment username required ho sakta hai; warna safe auto-fallback standard emojis dikhata hai.)*

## AWS EC2 24/7 Deploy
Ubuntu EC2 instance pe Git clone ke baad bas ek command chalayein:
```bash
bash deploy/ec2_setup.sh
```
Poora step-by-step guide `deploy/DEPLOY_EC2.md` me hai.

## Security Checklist
- Never commit `.env`, `data/`, or `*.sqlite3` files.
- Never paste your real `BOT_TOKEN`, `APINEX_API_KEY`, `.pem` key, or 2FA password into public chats.
- Use `slow` speed and batch sizes of `3–10` when tagging to minimize Telegram FloodWait risk.
