# -*- coding: utf-8 -*-
"""SQLite-слой: пользователи, кланы, казна, промокоды, ивенты, чаты."""
import json
import sqlite3
import time
from contextlib import contextmanager

import data


def now() -> float:
    return time.time()


class DB:
    def __init__(self, path: str = "game.db"):
        self.path = path
        self._init()

    @contextmanager
    def conn(self):
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        try:
            yield c
            c.commit()
        finally:
            c.close()

    def _init(self):
        with self.conn() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS users(
                    tg_id INTEGER PRIMARY KEY,
                    username TEXT DEFAULT '',
                    nick TEXT DEFAULT '',
                    money INTEGER DEFAULT 0,
                    bank INTEGER DEFAULT 0,
                    exp INTEGER DEFAULT 0,
                    level INTEGER DEFAULT 1,
                    btc REAL DEFAULT 0,
                    ore INTEGER DEFAULT 0,
                    cases TEXT DEFAULT '{}',
                    inv TEXT DEFAULT '{}',
                    biz TEXT DEFAULT '{}',
                    up TEXT DEFAULT '{}',
                    rating INTEGER DEFAULT 0,
                    words INTEGER DEFAULT 0,
                    words_won INTEGER DEFAULT 0,
                    daily REAL DEFAULT 0,
                    streak INTEGER DEFAULT 0,
                    last_dig REAL DEFAULT 0,
                    last_collect REAL DEFAULT 0,
                    last_rob REAL DEFAULT 0,
                    last_quest REAL DEFAULT 0,
                    last_water REAL DEFAULT 0,
                    last_gen REAL DEFAULT 0,
                    married INTEGER DEFAULT 0,
                    clan INTEGER DEFAULT 0,
                    day_limit REAL DEFAULT 0,
                    day_limit_date TEXT DEFAULT '',
                    banned INTEGER DEFAULT 0,
                    created REAL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS clans(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE,
                    owner INTEGER,
                    treasury INTEGER DEFAULT 0,
                    settings TEXT DEFAULT '{}',
                    created REAL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS promos(
                    code TEXT PRIMARY KEY,
                    amount INTEGER,
                    uses INTEGER,
                    expires REAL
                );
                CREATE TABLE IF NOT EXISTS events(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT,
                    prize INTEGER,
                    status TEXT DEFAULT 'open',
                    winner INTEGER DEFAULT 0,
                    participants TEXT DEFAULT '[]',
                    created REAL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS chats(
                    chat_id INTEGER PRIMARY KEY,
                    words TEXT DEFAULT '[]',
                    last_letter TEXT DEFAULT '',
                    words_count INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS ledger(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL, kind TEXT, a INTEGER, b INTEGER, amount INTEGER, note TEXT
                );
                """
            )

    # ---------- users ----------
    def ensure_user(self, tg_id: int, username: str = "") -> sqlite3.Row:
        with self.conn() as c:
            row = c.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()
            if row:
                if username and row["username"] != username:
                    c.execute("UPDATE users SET username=? WHERE tg_id=?", (username, tg_id))
                    row = c.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()
                return row
            c.execute(
                "INSERT INTO users(tg_id, username, nick, money, created) VALUES(?,?,?,?,?)",
                (tg_id, username or "", f"id{tg_id}", data.START_MONEY, now()),
            )
            return c.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()

    def user(self, tg_id: int):
        with self.conn() as c:
            return c.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()

    def by_username(self, username: str):
        with self.conn() as c:
            return c.execute(
                "SELECT * FROM users WHERE lower(username)=?", (username.lower().lstrip("@"),)
            ).fetchone()

    def update(self, tg_id: int, **fields):
        if not fields:
            return
        keys = ", ".join(f"{k}=?" for k in fields)
        with self.conn() as c:
            c.execute(f"UPDATE users SET {keys} WHERE tg_id=?", (*fields.values(), tg_id))

    def add_money(self, tg_id: int, amount: int):
        with self.conn() as c:
            c.execute("UPDATE users SET money = MAX(0, money + ?) WHERE tg_id=?", (amount, tg_id))

    def add_exp(self, tg_id: int, amount: int) -> int:
        with self.conn() as c:
            row = c.execute("SELECT exp FROM users WHERE tg_id=?", (tg_id,)).fetchone()
            exp = (row["exp"] if row else 0) + amount
            lvl = max(1, exp // data.LEVEL_STEP + 1)
            c.execute("UPDATE users SET exp=?, level=? WHERE tg_id=?", (exp, lvl, tg_id))
            return lvl

    def get_json(self, tg_id: int, field: str) -> dict:
        with self.conn() as c:
            row = c.execute(f"SELECT {field} FROM users WHERE tg_id=?", (tg_id,)).fetchone()
        try:
            return json.loads(row[field]) if row and row[field] else {}
        except (ValueError, TypeError):
            return {}

    def set_json(self, tg_id: int, field: str, value: dict):
        self.update(tg_id, **{field: json.dumps(value, ensure_ascii=False)})

    def top(self, field: str, limit: int = 10):
        with self.conn() as c:
            return c.execute(
                f"SELECT * FROM users WHERE banned=0 ORDER BY {field} DESC LIMIT ?", (limit,)
            ).fetchall()

    # ---------- state treasury ----------
    def state_treasury(self) -> int:
        with self.conn() as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY, treasury INTEGER DEFAULT 0)"
            )
            c.execute("INSERT OR IGNORE INTO state(id, treasury) VALUES(1, 50000)")
            return c.execute("SELECT treasury FROM state WHERE id=1").fetchone()["treasury"]

    def state_add(self, amount: int):
        with self.conn() as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY, treasury INTEGER DEFAULT 0)"
            )
            c.execute("INSERT OR IGNORE INTO state(id, treasury) VALUES(1, 50000)")
            c.execute(
                "UPDATE state SET treasury = MAX(0, treasury + ?) WHERE id=1", (amount,)
            )

    # ---------- clans ----------
    def clan(self, clan_id: int):
        with self.conn() as c:
            return c.execute("SELECT * FROM clans WHERE id=?", (clan_id,)).fetchone()

    def clan_by_name(self, name: str):
        with self.conn() as c:
            return c.execute(
                "SELECT * FROM clans WHERE lower(name)=lower(?)", (name,)
            ).fetchone()

    def create_clan(self, name: str, owner: int) -> int:
        with self.conn() as c:
            cur = c.execute(
                "INSERT INTO clans(name, owner, treasury, created) VALUES(?,?,0,?)",
                (name, owner, now()),
            )
            return cur.lastrowid

    def clan_members(self, clan_id: int):
        with self.conn() as c:
            return c.execute(
                "SELECT * FROM users WHERE clan=? ORDER BY exp DESC", (clan_id,)
            ).fetchall()

    def top_clans(self, limit: int = 10):
        with self.conn() as c:
            return c.execute(
                """SELECT cl.*, (SELECT COUNT(*) FROM users u WHERE u.clan=cl.id) AS members,
                          (SELECT COALESCE(SUM(money+bank),0) FROM users u2 WHERE u2.clan=cl.id) AS wealth
                   FROM clans cl ORDER BY cl.treasury + wealth DESC LIMIT ?""",
                (limit,),
            ).fetchall()

    # ---------- promos ----------
    def promo(self, code: str):
        with self.conn() as c:
            return c.execute("SELECT * FROM promos WHERE code=?", (code,)).fetchone()

    def promo_create(self, code: str, amount: int, uses: int, ttl: float):
        with self.conn() as c:
            c.execute(
                "INSERT OR REPLACE INTO promos(code, amount, uses, expires) VALUES(?,?,?,?)",
                (code.upper(), amount, uses, now() + ttl),
            )

    def promo_use(self, code: str) -> bool:
        with self.conn() as c:
            row = c.execute("SELECT * FROM promos WHERE code=?", (code,)).fetchone()
            if not row or row["uses"] <= 0 or row["expires"] < now():
                return False
            c.execute("UPDATE promos SET uses=uses-1 WHERE code=?", (code,))
            return True

    # ---------- events ----------
    def event_open(self):
        with self.conn() as c:
            return c.execute(
                "SELECT * FROM events WHERE status='open' ORDER BY id DESC LIMIT 1"
            ).fetchone()

    def event_create(self, title: str, prize: int) -> int:
        with self.conn() as c:
            cur = c.execute(
                "INSERT INTO events(title, prize, status, participants, created) VALUES(?,?, 'open','[]',?)",
                (title, prize, now()),
            )
            return cur.lastrowid

    def event_join(self, event_id: int, tg_id: int) -> bool:
        with self.conn() as c:
            row = c.execute("SELECT participants FROM events WHERE id=?", (event_id,)).fetchone()
            if not row:
                return False
            parts = json.loads(row["participants"] or "[]")
            if tg_id in parts:
                return False
            parts.append(tg_id)
            c.execute("UPDATE events SET participants=? WHERE id=?", (json.dumps(parts), event_id))
            return True

    def event_finish(self, event_id: int, winner: int):
        with self.conn() as c:
            c.execute(
                "UPDATE events SET status='done', winner=? WHERE id=?", (winner, event_id)
            )

    # ---------- chats ----------
    def chat(self, chat_id: int):
        with self.conn() as c:
            row = c.execute("SELECT * FROM chats WHERE chat_id=?", (chat_id,)).fetchone()
            if row:
                return row
            c.execute("INSERT INTO chats(chat_id) VALUES(?)", (chat_id,))
            return c.execute("SELECT * FROM chats WHERE chat_id=?", (chat_id,)).fetchone()

    def chat_update(self, chat_id: int, **fields):
        self.chat(chat_id)
        keys = ", ".join(f"{k}=?" for k in fields)
        with self.conn() as c:
            c.execute(f"UPDATE chats SET {keys} WHERE chat_id=?", (*fields.values(), chat_id))

    def top_chats(self, limit: int = 10):
        with self.conn() as c:
            return c.execute(
                "SELECT * FROM chats WHERE words_count>0 ORDER BY words_count DESC LIMIT ?",
                (limit,),
            ).fetchall()

    # ---------- ledger ----------
    def log(self, kind: str, a: int, b: int, amount: int, note: str = ""):
        with self.conn() as c:
            c.execute(
                "INSERT INTO ledger(ts, kind, a, b, amount, note) VALUES(?,?,?,?,?,?)",
                (now(), kind, a, b, amount, note),
            )
