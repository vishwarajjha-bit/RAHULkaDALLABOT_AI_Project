export interface FileEntry {
  path: string;
  group: 'Config' | 'Core' | 'Services' | 'Engine' | 'Handlers' | 'Tests & Docs';
  summary: string;
}

export const PROJECT_FILES: FileEntry[] = [
  {
    path: 'telegram_ai_bot/.env.example',
    group: 'Config',
    summary: 'Safe template for Bot Token, API ID/Hash, Admin IDs, Fernet key, and APInex gateway URL/model.',
  },
  {
    path: 'telegram_ai_bot/requirements.txt',
    group: 'Config',
    summary: 'Runtime Python packages: telethon, httpx, aiosqlite, cryptography, python-dotenv.',
  },
  {
    path: 'telegram_ai_bot/config/settings.py',
    group: 'Config',
    summary: 'Typed .env loader with placeholder detection and startup validation.',
  },
  {
    path: 'telegram_ai_bot/config/constants.py',
    group: 'Config',
    summary: '100+ dynamic Hinglish lines, emoji ghost pool, speed modes, templates, and AI mode options.',
  },
  {
    path: 'telegram_ai_bot/core/security.py',
    group: 'Core',
    summary: 'Fernet session encryption, phone masking, secret redaction, and strict admin/sub-admin ACL.',
  },
  {
    path: 'telegram_ai_bot/core/database.py',
    group: 'Core',
    summary: 'Async SQLite store for accounts, group configs, cached groups, schedules, settings, and audit logs.',
  },
  {
    path: 'telegram_ai_bot/core/context_buffer.py',
    group: 'Core',
    summary: 'Isolated per-group memory, reply-thread extraction, multi-user debouncer, cooldowns, and loop guard.',
  },
  {
    path: 'telegram_ai_bot/services/apinex_client.py',
    group: 'Services',
    summary: 'Async OpenAI-compatible client for api.apinex.bond/v1 with retries and dynamic fallback.',
  },
  {
    path: 'telegram_ai_bot/services/prompts.py',
    group: 'Services',
    summary: 'Chulbula, short-line Hinglish persona & AI auto-gen tag prompt builder with honest bio-consistent identity.',
  },
  {
    path: 'telegram_ai_bot/services/bot_api.py',
    group: 'Services',
    summary: 'Bot API 10.1+ wrapper with sendRichMessage, sendMessageDraft streaming reveal, RGB buttons, and HTML fallback.',
  },
  {
    path: 'telegram_ai_bot/services/backup_service.py',
    group: 'Services',
    summary: 'Dual backup (JSON state + password-free TXT report), JSON restore, and Log Channel sender.',
  },
  {
    path: 'telegram_ai_bot/services/emoji_pack.py',
    group: 'Services',
    summary: 'Real Telegram custom emoji & sticker registry (auto-import pack links, <tg-emoji>, icon_custom_emoji_id, Unicode fallback).',
  },
  {
    path: 'telegram_ai_bot/deploy/ec2_setup.sh',
    group: 'Config',
    summary: 'One-command AWS EC2 Ubuntu setup script installing venv, deps, Fernet key, and systemd service.',
  },
  {
    path: 'telegram_ai_bot/deploy/DEPLOY_EC2.md',
    group: 'Tests & Docs',
    summary: 'Step-by-step Hinglish AWS EC2 deployment guide with SSH, systemd, and live log commands.',
  },
  {
    path: 'telegram_ai_bot/engine/account_manager.py',
    group: 'Engine',
    summary: 'Persistent Telethon multi-account pool, Phone/OTP/2FA login, typing delay, and DM auto-reply.',
  },
  {
    path: 'telegram_ai_bot/engine/tagger.py',
    group: 'Engine',
    summary: 'Cached group scanner, filters, dynamic/custom/media/AI auto-gen modes, batching, auto-pin, auto-delete, schedules.',
  },
  {
    path: 'telegram_ai_bot/handlers/keyboards.py',
    group: 'Handlers',
    summary: 'RGB-styled Bot API inline keyboards and Virtual Numpad builder.',
  },
  {
    path: 'telegram_ai_bot/handlers/dashboard.py',
    group: 'Handlers',
    summary: 'Central update router, /start streaming reveal dashboard, global pause, backups, and sub-admins.',
  },
  {
    path: 'telegram_ai_bot/handlers/accounts_ui.py',
    group: 'Handlers',
    summary: 'Account onboarding (auto-deleting OTP/2FA messages), persona editor, group AI modes, and DM controls.',
  },
  {
    path: 'telegram_ai_bot/handlers/tagger_ui.py',
    group: 'Handlers',
    summary: 'Full interactive group revival wizard, live stop button, and schedule extend/cancel UI.',
  },
  {
    path: 'telegram_ai_bot/main.py',
    group: 'Handlers',
    summary: 'Graceful async startup restoring sessions, pending schedules, auto-backups, and polling loop.',
  },
  {
    path: 'telegram_ai_bot/tests/test_core.py',
    group: 'Tests & Docs',
    summary: 'Unit tests verifying config, security, context buffer, loop guard, prompts, rich blocks, and tagger helpers.',
  },
  {
    path: 'telegram_ai_bot/README.md',
    group: 'Tests & Docs',
    summary: 'Step-by-step setup guide, security checklist, and deployment commands.',
  },
];

export const ENV_FIELDS = [
  { key: 'APINEX_BASE_URL', defaultVal: 'https://api.apinex.bond/v1', label: 'APInex Base URL' },
  { key: 'APINEX_MODEL', defaultVal: 'free/deepseek-v4.1-flash', label: 'Chat Model ID' },
  { key: 'APINEX_TAG_MODEL', defaultVal: 'free/deepseek-v4.1-flash', label: 'Auto-Gen Tag Model ID' },
  { key: 'ADMIN_IDS', defaultVal: '123456789', label: 'Admin Telegram User IDs' },
  { key: 'DEFAULT_DM_COOLDOWN_HOURS', defaultVal: '12', label: 'DM Cooldown (Hours)' },
  { key: 'DEFAULT_DEBOUNCE_SECONDS', defaultVal: '4.5', label: 'Message Batch Window (Sec)' },
];
