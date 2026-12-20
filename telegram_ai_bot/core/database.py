"""Async SQLite database layer for accounts, group assignments, DM rules, schedules, and settings."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import aiosqlite
except ImportError:  # pragma: no cover - allows stdlib-only unit tests
    aiosqlite = None  # type: ignore[assignment]


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sub_admins (
    user_id INTEGER PRIMARY KEY,
    name TEXT DEFAULT '',
    permissions_json TEXT NOT NULL DEFAULT '[]',
    added_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_user_id INTEGER UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    username TEXT DEFAULT '',
    phone_masked TEXT NOT NULL,
    encrypted_session TEXT NOT NULL,
    persona TEXT NOT NULL,
    emoji_level TEXT DEFAULT 'medium',
    dm_enabled INTEGER DEFAULT 1,
    dm_custom_reply TEXT DEFAULT '',
    dm_cooldown_hours INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 1,
    status TEXT DEFAULT 'ready',
    last_error TEXT DEFAULT '',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS group_configs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    group_id INTEGER NOT NULL,
    group_title TEXT DEFAULT '',
    access_hash INTEGER DEFAULT 0,
    ai_mode TEXT DEFAULT 'reply_only',
    reply_probability REAL DEFAULT 0.35,
    cooldown_seconds INTEGER DEFAULT 20,
    enabled INTEGER DEFAULT 1,
    updated_at REAL NOT NULL,
    UNIQUE(account_id, group_id),
    FOREIGN KEY(account_id) REFERENCES accounts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS group_cache (
    account_id INTEGER NOT NULL,
    group_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    access_hash INTEGER DEFAULT 0,
    is_admin INTEGER DEFAULT 0,
    cached_at REAL NOT NULL,
    PRIMARY KEY(account_id, group_id),
    FOREIGN KEY(account_id) REFERENCES accounts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS schedules (
    id TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL,
    group_id INTEGER NOT NULL,
    group_title TEXT DEFAULT '',
    access_hash INTEGER DEFAULT 0,
    payload_json TEXT NOT NULL,
    run_at REAL NOT NULL,
    created_by INTEGER NOT NULL,
    status TEXT DEFAULT 'pending',
    created_at REAL NOT NULL,
    FOREIGN KEY(account_id) REFERENCES accounts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tag TEXT NOT NULL,
    actor_id INTEGER DEFAULT 0,
    details TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS known_users (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    saved_name TEXT DEFAULT '',
    username TEXT DEFAULT '',
    tg_display_name TEXT DEFAULT '',
    updated_at REAL NOT NULL,
    PRIMARY KEY(chat_id, user_id)
);

CREATE TABLE IF NOT EXISTS trigger_words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word TEXT UNIQUE NOT NULL,
    created_at REAL NOT NULL
);
"""


class Database:
    """Async SQLite repository wrapper using aiosqlite."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        if aiosqlite is None:
            raise RuntimeError("aiosqlite is required at runtime. Run: pip install -r requirements.txt")
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL;")
        await self._conn.execute("PRAGMA foreign_keys=ON;")
        await self._conn.executescript(SCHEMA_SQL)
        # One-time migration: switch existing accounts from old 12h lockout to reply-on-every-DM (0h)
        async with self._conn.execute("SELECT value FROM settings WHERE key = 'dm_cd_every_v1'") as cur:
            migrated = await cur.fetchone()
        if not migrated:
            await self._conn.execute("UPDATE accounts SET dm_cooldown_hours = 0")
            await self._conn.execute(
                "INSERT INTO settings(key, value) VALUES('dm_cd_every_v1', '1') "
                "ON CONFLICT(key) DO UPDATE SET value = '1'"
            )
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database not connected. Call await db.connect() first.")
        return self._conn

    # --- Known User Memory (per chat_id + user_id) ---
    async def get_known_user(self, chat_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        async with self.conn.execute(
            "SELECT * FROM known_users WHERE chat_id = ? AND user_id = ?",
            (int(chat_id), int(user_id)),
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

    async def upsert_known_user(
        self,
        chat_id: int,
        user_id: int,
        saved_name: str = "",
        username: str = "",
        tg_display_name: str = "",
    ) -> None:
        if not user_id:
            return
        now = time.time()
        clean_saved = (saved_name or "").strip()[:32]
        clean_user = (username or "").strip().lstrip("@")[:40]
        clean_tg = (tg_display_name or "").strip()[:48]
        await self.conn.execute(
            "INSERT INTO known_users(chat_id, user_id, saved_name, username, tg_display_name, updated_at) "
            "VALUES(?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(chat_id, user_id) DO UPDATE SET "
            "saved_name = CASE WHEN excluded.saved_name != '' THEN excluded.saved_name ELSE known_users.saved_name END, "
            "username = CASE WHEN excluded.username != '' THEN excluded.username ELSE known_users.username END, "
            "tg_display_name = CASE WHEN excluded.tg_display_name != '' THEN excluded.tg_display_name ELSE known_users.tg_display_name END, "
            "updated_at = excluded.updated_at",
            (int(chat_id), int(user_id), clean_saved, clean_user, clean_tg, now),
        )
        await self.conn.commit()

    async def get_known_users_map(self, chat_id: int, user_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        ids = [int(u) for u in set(user_ids) if u]
        if not ids:
            return {}
        placeholders = ",".join("?" for _ in ids)
        async with self.conn.execute(
            f"SELECT * FROM known_users WHERE chat_id = ? AND user_id IN ({placeholders})",
            [int(chat_id), *ids],
        ) as cur:
            rows = await cur.fetchall()
            return {int(r["user_id"]): dict(r) for r in rows}

    # --- Trigger Words (global case-insensitive group auto-reply starters) ---
    async def list_trigger_words(self) -> List[Dict[str, Any]]:
        async with self.conn.execute(
            "SELECT id, word, created_at FROM trigger_words ORDER BY id ASC"
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    async def add_trigger_word(self, word: str) -> tuple[bool, Optional[int], str]:
        normalized = " ".join((word or "").split()).strip().lower()
        if not normalized:
            return (False, None, "")
        async with self.conn.execute(
            "SELECT id FROM trigger_words WHERE word = ?", (normalized,)
        ) as cur:
            existing = await cur.fetchone()
        if existing:
            return (False, int(existing["id"]), normalized)
        now = time.time()
        cur = await self.conn.execute(
            "INSERT INTO trigger_words(word, created_at) VALUES(?, ?)",
            (normalized, now),
        )
        await self.conn.commit()
        return (True, int(cur.lastrowid) if cur.lastrowid else None, normalized)

    async def delete_trigger_word(self, word_id: int) -> None:
        await self.conn.execute("DELETE FROM trigger_words WHERE id = ?", (int(word_id),))
        await self.conn.commit()

    async def clear_trigger_words(self) -> None:
        await self.conn.execute("DELETE FROM trigger_words")
        await self.conn.commit()

    # --- Settings ---
    async def get_setting(self, key: str, default: Optional[str] = None) -> Optional[str]:
        async with self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)) as cur:
            row = await cur.fetchone()
            return str(row["value"]) if row else default

    async def set_setting(self, key: str, value: str) -> None:
        await self.conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )
        await self.conn.commit()

    async def get_all_settings(self) -> Dict[str, str]:
        async with self.conn.execute("SELECT key, value FROM settings") as cur:
            rows = await cur.fetchall()
            return {str(r["key"]): str(r["value"]) for r in rows}

    # --- Sub-Admins ---
    async def list_sub_admins(self) -> List[Dict[str, Any]]:
        async with self.conn.execute("SELECT * FROM sub_admins ORDER BY added_at DESC") as cur:
            rows = await cur.fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["permissions"] = json.loads(d.pop("permissions_json", "[]") or "[]")
                result.append(d)
            return result

    async def get_sub_admin_perms(self, user_id: int) -> Optional[List[str]]:
        async with self.conn.execute(
            "SELECT permissions_json FROM sub_admins WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()
            if not row:
                return None
            return json.loads(row["permissions_json"] or "[]")

    async def upsert_sub_admin(self, user_id: int, name: str, permissions: List[str]) -> None:
        await self.conn.execute(
            "INSERT INTO sub_admins(user_id, name, permissions_json, added_at) VALUES(?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET name=excluded.name, permissions_json=excluded.permissions_json",
            (user_id, name, json.dumps(sorted(set(permissions))), time.time()),
        )
        await self.conn.commit()

    async def delete_sub_admin(self, user_id: int) -> None:
        await self.conn.execute("DELETE FROM sub_admins WHERE user_id = ?", (user_id,))
        await self.conn.commit()

    # --- Accounts ---
    async def upsert_account(
        self,
        tg_user_id: int,
        display_name: str,
        username: str,
        phone_masked: str,
        encrypted_session: str,
        persona: str,
        dm_cooldown_hours: int = 0,
    ) -> int:
        now = time.time()
        await self.conn.execute(
            """
            INSERT INTO accounts(
                tg_user_id, display_name, username, phone_masked,
                encrypted_session, persona, dm_cooldown_hours, is_active, status, created_at
            ) VALUES(?, ?, ?, ?, ?, ?, ?, 1, 'online', ?)
            ON CONFLICT(tg_user_id) DO UPDATE SET
                display_name = excluded.display_name,
                username = excluded.username,
                phone_masked = excluded.phone_masked,
                encrypted_session = excluded.encrypted_session,
                is_active = 1,
                status = 'online',
                last_error = ''
            """,
            (tg_user_id, display_name, username, phone_masked, encrypted_session, persona, dm_cooldown_hours, now),
        )
        await self.conn.commit()
        async with self.conn.execute("SELECT id FROM accounts WHERE tg_user_id = ?", (tg_user_id,)) as cur:
            row = await cur.fetchone()
            return int(row["id"])

    async def list_accounts(self) -> List[Dict[str, Any]]:
        async with self.conn.execute("SELECT * FROM accounts ORDER BY id ASC") as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    async def get_account(self, account_id: int) -> Optional[Dict[str, Any]]:
        async with self.conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

    async def update_account(self, account_id: int, **fields: Any) -> None:
        if not fields:
            return
        allowed = {
            "display_name", "username", "persona", "emoji_level",
            "dm_enabled", "dm_custom_reply", "dm_cooldown_hours",
            "is_active", "status", "last_error", "encrypted_session",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        clause = ", ".join(f"{k} = ?" for k in updates.keys())
        params = list(updates.values()) + [account_id]
        await self.conn.execute(f"UPDATE accounts SET {clause} WHERE id = ?", params)
        await self.conn.commit()

    async def delete_account(self, account_id: int) -> None:
        await self.conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        await self.conn.commit()

    # --- Group Configs ---
    async def upsert_group_config(
        self,
        account_id: int,
        group_id: int,
        group_title: str,
        access_hash: int = 0,
        ai_mode: str = "reply_only",
        reply_probability: float = 0.35,
        cooldown_seconds: int = 20,
        enabled: int = 1,
    ) -> None:
        await self.conn.execute(
            """
            INSERT INTO group_configs(
                account_id, group_id, group_title, access_hash,
                ai_mode, reply_probability, cooldown_seconds, enabled, updated_at
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(account_id, group_id) DO UPDATE SET
                group_title = excluded.group_title,
                access_hash = excluded.access_hash,
                ai_mode = excluded.ai_mode,
                reply_probability = excluded.reply_probability,
                cooldown_seconds = excluded.cooldown_seconds,
                enabled = excluded.enabled,
                updated_at = excluded.updated_at
            """,
            (account_id, group_id, group_title, access_hash, ai_mode, reply_probability, cooldown_seconds, enabled, time.time()),
        )
        await self.conn.commit()

    async def get_group_config(self, account_id: int, group_id: int) -> Optional[Dict[str, Any]]:
        async with self.conn.execute(
            "SELECT * FROM group_configs WHERE account_id = ? AND group_id = ?",
            (account_id, group_id),
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None

    async def list_group_configs(self, account_id: Optional[int] = None) -> List[Dict[str, Any]]:
        if account_id is not None:
            query = "SELECT * FROM group_configs WHERE account_id = ? ORDER BY updated_at DESC"
            params: tuple[Any, ...] = (account_id,)
        else:
            query = "SELECT * FROM group_configs ORDER BY updated_at DESC"
            params = ()
        async with self.conn.execute(query, params) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    async def delete_group_config(self, account_id: int, group_id: int) -> None:
        await self.conn.execute(
            "DELETE FROM group_configs WHERE account_id = ? AND group_id = ?",
            (account_id, group_id),
        )
        await self.conn.commit()

    # --- Cached Groups ---
    async def save_group_cache(self, account_id: int, groups: List[Dict[str, Any]]) -> None:
        await self.conn.execute("DELETE FROM group_cache WHERE account_id = ?", (account_id,))
        now = time.time()
        await self.conn.executemany(
            "INSERT INTO group_cache(account_id, group_id, title, access_hash, is_admin, cached_at) "
            "VALUES(?, ?, ?, ?, ?, ?)",
            [
                (account_id, g["group_id"], g["title"], g.get("access_hash", 0), 1 if g.get("is_admin") else 0, now)
                for g in groups
            ],
        )
        await self.conn.commit()

    async def get_group_cache(self, account_id: int) -> List[Dict[str, Any]]:
        async with self.conn.execute(
            "SELECT * FROM group_cache WHERE account_id = ? ORDER BY is_admin DESC, title ASC",
            (account_id,),
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    # --- Schedules ---
    async def add_schedule(
        self,
        schedule_id: str,
        account_id: int,
        group_id: int,
        group_title: str,
        access_hash: int,
        payload: Dict[str, Any],
        run_at: float,
        created_by: int,
    ) -> None:
        await self.conn.execute(
            """
            INSERT INTO schedules(id, account_id, group_id, group_title, access_hash, payload_json, run_at, created_by, status, created_at)
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (schedule_id, account_id, group_id, group_title, access_hash, json.dumps(payload), run_at, created_by, time.time()),
        )
        await self.conn.commit()

    async def list_pending_schedules(self) -> List[Dict[str, Any]]:
        async with self.conn.execute(
            "SELECT * FROM schedules WHERE status = 'pending' ORDER BY run_at ASC"
        ) as cur:
            rows = await cur.fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
                result.append(d)
            return result

    async def update_schedule_run_at(self, schedule_id: str, new_run_at: float) -> None:
        await self.conn.execute("UPDATE schedules SET run_at = ? WHERE id = ?", (new_run_at, schedule_id))
        await self.conn.commit()

    async def update_schedule_status(self, schedule_id: str, status: str) -> None:
        await self.conn.execute("UPDATE schedules SET status = ? WHERE id = ?", (status, schedule_id))
        await self.conn.commit()

    # --- Audit Logs ---
    async def add_audit_log(self, tag: str, actor_id: int, details: str) -> None:
        await self.conn.execute(
            "INSERT INTO audit_logs(tag, actor_id, details, created_at) VALUES(?, ?, ?, ?)",
            (tag, actor_id, details[:1500], time.time()),
        )
        await self.conn.commit()

    async def list_recent_logs(self, limit: int = 20) -> List[Dict[str, Any]]:
        async with self.conn.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    # --- Full Safe Export / Import ---
    async def export_snapshot(self, include_sessions: bool = True) -> Dict[str, Any]:
        accounts = await self.list_accounts()
        if not include_sessions:
            for acc in accounts:
                acc.pop("encrypted_session", None)
        return {
            "version": 1,
            "exported_at": time.time(),
            "settings": await self.get_all_settings(),
            "sub_admins": await self.list_sub_admins(),
            "accounts": accounts,
            "group_configs": await self.list_group_configs(),
            "schedules": await self.list_pending_schedules(),
            "trigger_words": [w["word"] for w in await self.list_trigger_words()],
        }

    async def import_snapshot(self, snapshot: Dict[str, Any]) -> Dict[str, int]:
        counts = {"settings": 0, "sub_admins": 0, "accounts": 0, "group_configs": 0, "trigger_words": 0}
        for k, v in (snapshot.get("settings") or {}).items():
            await self.set_setting(str(k), str(v))
            counts["settings"] += 1

        for sa in (snapshot.get("sub_admins") or []):
            await self.upsert_sub_admin(
                int(sa["user_id"]),
                str(sa.get("name", "")),
                list(sa.get("permissions", [])),
            )
            counts["sub_admins"] += 1

        tg_to_local_id: Dict[int, int] = {}
        old_id_to_new_id: Dict[int, int] = {}
        for acc in (snapshot.get("accounts") or []):
            enc_sess = acc.get("encrypted_session", "")
            if not enc_sess:
                continue
            new_id = await self.upsert_account(
                tg_user_id=int(acc["tg_user_id"]),
                display_name=str(acc.get("display_name", "Account")),
                username=str(acc.get("username", "")),
                phone_masked=str(acc.get("phone_masked", "***")),
                encrypted_session=str(enc_sess),
                persona=str(acc.get("persona", "")),
                dm_cooldown_hours=int(acc.get("dm_cooldown_hours", 0)),
            )
            await self.update_account(
                new_id,
                emoji_level=str(acc.get("emoji_level", "medium")),
                dm_enabled=int(acc.get("dm_enabled", 1)),
                dm_custom_reply=str(acc.get("dm_custom_reply", "")),
                is_active=int(acc.get("is_active", 1)),
            )
            tg_to_local_id[int(acc["tg_user_id"])] = new_id
            old_id_to_new_id[int(acc.get("id", new_id))] = new_id
            counts["accounts"] += 1

        for gc in (snapshot.get("group_configs") or []):
            mapped_acc_id = old_id_to_new_id.get(int(gc.get("account_id", 0)))
            if not mapped_acc_id:
                continue
            await self.upsert_group_config(
                account_id=mapped_acc_id,
                group_id=int(gc["group_id"]),
                group_title=str(gc.get("group_title", "")),
                access_hash=int(gc.get("access_hash", 0)),
                ai_mode=str(gc.get("ai_mode", "reply_only")),
                reply_probability=float(gc.get("reply_probability", 0.35)),
                cooldown_seconds=int(gc.get("cooldown_seconds", 20)),
                enabled=int(gc.get("enabled", 1)),
            )
            counts["group_configs"] += 1

        for tw in (snapshot.get("trigger_words") or []):
            added, _wid, _norm = await self.add_trigger_word(str(tw))
            if added:
                counts["trigger_words"] += 1

        return counts
