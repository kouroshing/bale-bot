import asyncio
from datetime import datetime, timedelta
import json
import re
import sqlite3
from typing import Any
import jdatetime
from zoneinfo import ZoneInfo

DB_PATH = "data/database.db"

PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ENGLISH_DIGITS = "0123456789"
PERSIAN_TO_EN = str.maketrans(PERSIAN_DIGITS, ENGLISH_DIGITS)

# --- King / empire ranks (7 tiers from XP; max level 7) ---
# Level 1 = lowest, 7 = highest. Names match product copy (Persian + English gloss).
KING_RANK_NAMES_FA: tuple[str, ...] = (
    "بردیا",
    "کمبوجیه",
    "خشایارشا",
    "اردشیر",
    "شاپور",
    "داریوش بزرگ",
    "کوروش بزرگ",
)
KING_RANK_NAMES_EN: tuple[str, ...] = (
    "Bardiya",
    "Cambyses",
    "Xerxes",
    "Artaxerxes",
    "Shapur",
    "Darius the Great",
    "Cyrus the Great",
)
# Minimum XP required to be at king level N (N = 1..7). Gaps widen toward top tiers.
KING_LEVEL_MIN_XP: tuple[int, ...] = (0, 50, 150, 300, 500, 750, 1100)


def king_level_from_xp(xp: int | None) -> int:
    """Map stored user XP to king rank level 1..7 (capped)."""
    v = max(0, int(xp or 0))
    for level in range(7, 0, -1):
        if v >= KING_LEVEL_MIN_XP[level - 1]:
            return level
    return 1


def king_rank_name_fa(level: int) -> str:
    lv = max(1, min(7, int(level)))
    return KING_RANK_NAMES_FA[lv - 1]


def king_level_label_persian(level: int) -> str:
    """Single-digit Persian numeral for level (۱..۷)."""
    lv = max(1, min(7, int(level)))
    return PERSIAN_DIGITS[lv]


def king_title_display(xp: int | None) -> str:
    """Emoji title for dashboards / admin lines (Persian + English)."""
    lv = king_level_from_xp(xp)
    fa = KING_RANK_NAMES_FA[lv - 1]
    en = KING_RANK_NAMES_EN[lv - 1]
    return f"👑 {fa} ({en})"


def _parse_meetup_datetime(datetime_str: str) -> datetime | None:
    normalized = (datetime_str or "").translate(PERSIAN_TO_EN).strip()
    match = re.search(
        r"(?P<y>\d{4})/(?P<m>\d{1,2})/(?P<d>\d{1,2}).*?(?P<h>\d{1,2}):(?P<min>\d{1,2})",
        normalized,
    )
    if not match:
        return None
    try:
        jy = int(match.group("y"))
        jm = int(match.group("m"))
        jd = int(match.group("d"))
        hh = int(match.group("h"))
        mm = int(match.group("min"))
        g_date = jdatetime.date(jy, jm, jd).togregorian()
        return datetime(
            g_date.year,
            g_date.month,
            g_date.day,
            hh,
            mm,
        )
    except Exception:
        return None


async def init_db() -> None:
    def _init() -> None:
        with sqlite3.connect(DB_PATH) as db:
            # WAL improves concurrent read/write throughput; keep connections short-lived per call below.
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    wallet_balance INTEGER DEFAULT 0,
                    xp INTEGER DEFAULT 0,
                    invited_by INTEGER,
                    referred_by INTEGER DEFAULT NULL,
                    referred_by_id INTEGER DEFAULT NULL,
                    referral_reward_paid INTEGER DEFAULT 0,
                    full_name TEXT,
                    phone_number TEXT,
                    age INTEGER,
                    gender TEXT,
                    province TEXT,
                    is_registered INTEGER DEFAULT 0,
                    is_organizer INTEGER DEFAULT 0,
                    organizer_level TEXT DEFAULT 'bronze',
                    application_status TEXT DEFAULT 'none',
                    id_card_front_id TEXT,
                    id_card_back_id TEXT,
                    contract_video_id TEXT,
                    subscription_expiry TEXT,
                    withdrawable_balance INTEGER DEFAULT 0,
                    is_banned INTEGER DEFAULT 0
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS meetups (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    organizer_id INTEGER,
                    photo_id TEXT,
                    title TEXT,
                    category TEXT,
                    description TEXT,
                    capacity INTEGER,
                    gender_pref TEXT,
                    gender_filter TEXT DEFAULT 'all',
                    age_limit TEXT,
                    area TEXT,
                    start_date TEXT,
                    end_date TEXT,
                    datetime_str TEXT,
                    end_time TEXT,
                    price INTEGER,
                    price_male INTEGER,
                    price_female INTEGER,
                    status TEXT DEFAULT 'pending',
                    province TEXT,
                    early_bird_price INTEGER,
                    early_bird_limit INTEGER DEFAULT 0,
                    regular_price INTEGER,
                    total_collected INTEGER DEFAULT 0,
                    is_featured INTEGER DEFAULT 0,
                    is_pinned INTEGER DEFAULT 0,
                    pinned_until TEXT,
                    exact_location TEXT,
                    reminder_sent INTEGER DEFAULT 0,
                    survey_sent INTEGER DEFAULT 0
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS registrations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    meetup_id INTEGER NOT NULL,
                    paid_price INTEGER NOT NULL,
                    cashback_amount INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(user_id, meetup_id)
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS waitlist (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    meetup_id INTEGER NOT NULL,
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(user_id, meetup_id)
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS meetup_attendances (
                    user_id INTEGER NOT NULL,
                    meetup_id INTEGER NOT NULL,
                    recorded_at TEXT DEFAULT (datetime('now')),
                    PRIMARY KEY (user_id, meetup_id)
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS meetup_registrations (
                    user_id INTEGER NOT NULL,
                    meetup_id INTEGER NOT NULL,
                    paid INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now')),
                    PRIMARY KEY (user_id, meetup_id)
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS meetup_ratings (
                    user_id INTEGER NOT NULL,
                    meetup_id INTEGER NOT NULL,
                    rating REAL NOT NULL,
                    created_at TEXT DEFAULT (datetime('now')),
                    PRIMARY KEY (user_id, meetup_id)
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    meetup_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    organizer_id INTEGER NOT NULL,
                    rating INTEGER NOT NULL,
                    comment TEXT,
                    created_at TEXT DEFAULT (datetime('now')),
                    UNIQUE(meetup_id, user_id)
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS interactions (
                    sender_id INTEGER,
                    receiver_id INTEGER,
                    count INTEGER DEFAULT 1,
                    UNIQUE(sender_id, receiver_id)
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS withdrawal_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    amount INTEGER NOT NULL,
                    card_number TEXT NOT NULL,
                    sheba TEXT NOT NULL,
                    account_name TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT DEFAULT (datetime('now')),
                    paid_at TEXT
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS payment_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    amount_toman INTEGER NOT NULL,
                    purpose TEXT NOT NULL,
                    meta TEXT,
                    authority TEXT UNIQUE,
                    ref_id TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT DEFAULT (datetime('now')),
                    verified_at TEXT
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS campaigns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    code TEXT UNIQUE NOT NULL,
                    clicks INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now'))
                )
                """
            )
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS bot_admins (
                    user_id INTEGER PRIMARY KEY,
                    promoted_by INTEGER,
                    created_at TEXT DEFAULT (datetime('now'))
                )
                """
            )
            db.execute("INSERT OR IGNORE INTO bot_admins (user_id) VALUES (1002489873)")
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS whispers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender_id INTEGER NOT NULL,
                    receiver_id INTEGER NOT NULL,
                    message_text TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now'))
                )
                """
            )
            columns = {
                row[1]
                for row in db.execute("PRAGMA table_info(users)").fetchall()
            }
            meetup_columns = {
                row[1]
                for row in db.execute("PRAGMA table_info(meetups)").fetchall()
            }
            if "invited_by" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN invited_by INTEGER")
            if "full_name" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN full_name TEXT")
            if "phone_number" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN phone_number TEXT")
            if "age" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN age INTEGER")
            if "gender" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN gender TEXT")
            if "province" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN province TEXT")
            if "is_registered" not in columns:
                db.execute(
                    "ALTER TABLE users ADD COLUMN is_registered INTEGER DEFAULT 0"
                )
            if "is_organizer" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN is_organizer INTEGER DEFAULT 0")
            if "organizer_level" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN organizer_level TEXT DEFAULT 'bronze'")
            if "application_status" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN application_status TEXT DEFAULT 'none'")
            if "id_card_front_id" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN id_card_front_id TEXT")
            if "id_card_back_id" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN id_card_back_id TEXT")
            if "contract_video_id" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN contract_video_id TEXT")
            if "subscription_expiry" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN subscription_expiry TEXT")
            if "withdrawable_balance" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN withdrawable_balance INTEGER DEFAULT 0")
            if "is_banned" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN is_banned INTEGER DEFAULT 0")
            if "last_ticket_time" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN last_ticket_time TEXT")
            if "referred_by" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN referred_by INTEGER DEFAULT NULL")
            if "referred_by_id" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN referred_by_id INTEGER DEFAULT NULL")
            if "referral_reward_paid" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN referral_reward_paid INTEGER DEFAULT 0")
            if "xp" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN xp INTEGER DEFAULT 0")
            if "warns" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN warns INTEGER DEFAULT 0")
            if "security_warns" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN security_warns INTEGER DEFAULT 0")
            if "campaign_source" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN campaign_source TEXT")
            if "total_messages" not in columns:
                db.execute("ALTER TABLE users ADD COLUMN total_messages INTEGER DEFAULT 0")
            if "relationship_status" not in columns:
                db.execute(
                    "ALTER TABLE users ADD COLUMN relationship_status TEXT DEFAULT 'نامشخص'"
                )
            if "created_at" not in columns:
                # SQLite rejects non-constant DEFAULT on ALTER ADD; use a literal default then normalize.
                db.execute(
                    "ALTER TABLE users ADD COLUMN created_at TEXT DEFAULT '2026-05-10 00:00:00'"
                )
                db.execute(
                    "UPDATE users SET created_at = datetime('now') WHERE created_at = '2026-05-10 00:00:00' OR created_at IS NULL"
                )
            if "photo_id" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN photo_id TEXT")
            if "province" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN province TEXT")
            if "early_bird_price" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN early_bird_price INTEGER")
            if "early_bird_limit" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN early_bird_limit INTEGER DEFAULT 0")
            if "regular_price" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN regular_price INTEGER")
            if "total_collected" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN total_collected INTEGER DEFAULT 0")
            if "is_pinned" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN is_pinned INTEGER DEFAULT 0")
            if "pinned_until" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN pinned_until TEXT")
            if "is_featured" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN is_featured INTEGER DEFAULT 0")
            if "exact_location" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN exact_location TEXT")
            if "reminder_sent" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN reminder_sent INTEGER DEFAULT 0")
            if "survey_sent" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN survey_sent INTEGER DEFAULT 0")
            if "end_time" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN end_time TEXT")
            if "start_date" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN start_date TEXT")
            if "end_date" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN end_date TEXT")
            if "gender_filter" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN gender_filter TEXT DEFAULT 'all'")
            if "price_male" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN price_male INTEGER")
            if "price_female" not in meetup_columns:
                db.execute("ALTER TABLE meetups ADD COLUMN price_female INTEGER")
            reg_columns = {
                row[1]
                for row in db.execute("PRAGMA table_info(registrations)").fetchall()
            }
            if "status" not in reg_columns:
                db.execute("ALTER TABLE registrations ADD COLUMN status TEXT DEFAULT 'active'")
            withdrawal_columns = {
                row[1]
                for row in db.execute("PRAGMA table_info(withdrawal_requests)").fetchall()
            }
            if "account_name" not in withdrawal_columns:
                db.execute("ALTER TABLE withdrawal_requests ADD COLUMN account_name TEXT")
            payment_columns = {
                row[1]
                for row in db.execute("PRAGMA table_info(payment_transactions)").fetchall()
            }
            if "meta" not in payment_columns:
                db.execute("ALTER TABLE payment_transactions ADD COLUMN meta TEXT")
            db.execute(
                "UPDATE users SET created_at = '2026-05-09 00:00:00' WHERE created_at IS NULL"
            )
            db.commit()

    await asyncio.to_thread(_init)


async def create_whisper(sender_id: int, receiver_id: int, message_text: str) -> int:
    def _create() -> int:
        with sqlite3.connect(DB_PATH) as db:
            cur = db.execute(
                """
                INSERT INTO whispers (sender_id, receiver_id, message_text, is_read)
                VALUES (?, ?, ?, 0)
                """,
                (sender_id, receiver_id, message_text),
            )
            db.commit()
            return int(cur.lastrowid)

    return await asyncio.to_thread(_create)


async def get_whisper(whisper_id: int) -> dict | None:
    def _get() -> dict | None:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM whispers WHERE id = ?",
                (whisper_id,),
            ).fetchone()
            return dict(row) if row else None

    return await asyncio.to_thread(_get)


async def mark_whisper_as_read(whisper_id: int) -> None:
    def _mark() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "UPDATE whispers SET is_read = 1 WHERE id = ?",
                (whisper_id,),
            )
            db.commit()

    await asyncio.to_thread(_mark)


async def add_user(
    user_id: int,
    username: str | None,
    invited_by: int | None = None,
    age: int | None = None,
    gender: str | None = None,
    province: str | None = None,
    campaign_source: str | None = None,
) -> None:
    def _add() -> None:
        created_at = datetime.now().isoformat(timespec="seconds")
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                INSERT OR IGNORE INTO users (
                    user_id, username, invited_by, age, gender, province, campaign_source, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, username, invited_by, age, gender, province, campaign_source, created_at),
            )
            db.execute(
                """
                UPDATE users
                SET username = COALESCE(?, username),
                    age = COALESCE(?, age),
                    gender = COALESCE(?, gender),
                    province = COALESCE(?, province),
                    campaign_source = COALESCE(?, campaign_source),
                    created_at = COALESCE(created_at, ?)
                WHERE user_id = ?
                """,
                (username, age, gender, province, campaign_source, created_at, user_id),
            )
            db.commit()

    await asyncio.to_thread(_add)


async def create_new_campaign(name: str, code: str) -> bool:
    def _create() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            try:
                db.execute(
                    "INSERT INTO campaigns (name, code) VALUES (?, ?)",
                    (name.strip(), code.strip()),
                )
                db.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    return await asyncio.to_thread(_create)


async def increment_campaign_click(code: str) -> None:
    def _inc() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "UPDATE campaigns SET clicks = COALESCE(clicks, 0) + 1 WHERE code = ?",
                (code.strip(),),
            )
            db.commit()

    await asyncio.to_thread(_inc)


async def add_warn(user_id: int) -> int:
    """Increment user's warning counter and return current warns."""

    def _add() -> int:
        with sqlite3.connect(DB_PATH) as db:
            db.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
            db.execute(
                "UPDATE users SET warns = COALESCE(warns, 0) + 1 WHERE user_id = ?",
                (user_id,),
            )
            db.commit()
            row = db.execute(
                "SELECT COALESCE(warns, 0) FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    return await asyncio.to_thread(_add)


async def remove_warn(user_id: int) -> int:
    """Decrease user's admin ``warns`` by 1 (not below 0). Returns the new count."""

    def _remove() -> int:
        with sqlite3.connect(DB_PATH) as db:
            db.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
            db.execute(
                "UPDATE users SET warns = MAX(0, COALESCE(warns, 0) - 1) WHERE user_id = ?",
                (user_id,),
            )
            db.commit()
            row = db.execute(
                "SELECT COALESCE(warns, 0) FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    return await asyncio.to_thread(_remove)


async def reset_warns(user_id: int) -> None:
    """Reset user's warning counter to zero."""

    def _reset() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
            db.execute("UPDATE users SET warns = 0 WHERE user_id = ?", (user_id,))
            db.commit()

    await asyncio.to_thread(_reset)


async def get_all_campaigns() -> list[dict]:
    """List campaigns ordered by newest first for dashboards/reports."""

    def _get() -> list[dict]:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT id, name, code, COALESCE(clicks, 0) AS clicks, created_at
                FROM campaigns
                ORDER BY id DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    return await asyncio.to_thread(_get)


async def get_user(user_id: int) -> dict | None:
    """Full row fetch; uses one short `with sqlite3.connect` block inside the worker thread."""

    def _get() -> dict | None:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["warn_count"] = int(d.get("security_warns") or 0)
            return d

    return await asyncio.to_thread(_get)


async def increment_user_security_warns(user_id: int, username: str | None = None) -> int:
    """Persistent strike counter for group moderation (5 strikes → ban). Separate from admin ``warns``."""

    def _inc() -> int:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
                (user_id, username),
            )
            db.execute(
                "UPDATE users SET security_warns = COALESCE(security_warns, 0) + 1 WHERE user_id = ?",
                (user_id,),
            )
            db.commit()
            row = db.execute(
                "SELECT COALESCE(security_warns, 0) FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    return await asyncio.to_thread(_inc)


async def get_user_identity_snapshot(user_id: int) -> dict | None:
    """Single-query profile row for ASL / identity card (minimal columns)."""

    def _fetch() -> dict | None:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                """
                SELECT
                    u.full_name,
                    u.age,
                    u.province,
                    COALESCE(NULLIF(TRIM(u.relationship_status), ''), 'نامشخص')
                        AS relationship_status,
                    COALESCE(u.xp, 0) AS xp,
                    COALESCE(u.is_organizer, 0) AS is_organizer,
                    COALESCE(u.organizer_level, 'bronze') AS organizer_level,
                    COALESCE(u.is_registered, 0) AS is_registered,
                    COALESCE(
                        NULLIF(TRIM(u.created_at), ''),
                        (
                            SELECT MIN(r.created_at)
                            FROM registrations r
                            WHERE r.user_id = u.user_id
                              AND COALESCE(r.status, 'active') = 'active'
                        )
                    ) AS auth_since
                FROM users u
                WHERE u.user_id = ?
                """,
                (user_id,),
            ).fetchone()
            return dict(row) if row else None

    return await asyncio.to_thread(_fetch)


async def is_user_banned(user_id: int) -> bool:
    def _is_banned() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT is_banned FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return bool(row[0]) if row else False

    return await asyncio.to_thread(_is_banned)


async def set_user_banned(user_id: int, banned: bool = True) -> None:
    def _set() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "UPDATE users SET is_banned = ? WHERE user_id = ?",
                (1 if banned else 0, user_id),
            )
            db.commit()

    await asyncio.to_thread(_set)


async def count_referrals(user_id: int) -> int:
    def _count() -> int:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT COUNT(*) FROM users WHERE COALESCE(referred_by, invited_by) = ?",
                (user_id,),
            ).fetchone()
            return int(row[0]) if row else 0

    return await asyncio.to_thread(_count)


REFERRER_MEETUP_REWARD_TOMAN = 20_000

# Completed registration: same fields set in update_user_registration (final step);
# is_registered=1 plus full_name, phone, age, gender, province — matches is_user_fully_registered
# in main.py (full_name, gender, is_registered) with DB-level checks for phone/age/province.
_REFERRAL_COUNT_COMPLETED_WHERE = """
    referred_by = ?
    AND is_registered = 1
    AND full_name IS NOT NULL AND TRIM(full_name) != ''
    AND phone_number IS NOT NULL AND TRIM(phone_number) != ''
    AND age IS NOT NULL
    AND gender IS NOT NULL AND TRIM(gender) != ''
    AND province IS NOT NULL AND TRIM(province) != ''
"""

_REFERRAL_COUNT_COMPLETED_WHERE_U = """
    u.referred_by = ?
    AND u.is_registered = 1
    AND u.full_name IS NOT NULL AND TRIM(u.full_name) != ''
    AND u.phone_number IS NOT NULL AND TRIM(u.phone_number) != ''
    AND u.age IS NOT NULL
    AND u.gender IS NOT NULL AND TRIM(u.gender) != ''
    AND u.province IS NOT NULL AND TRIM(u.province) != ''
"""


async def get_referrer_dashboard_stats(referrer_user_id: int) -> dict[str, int]:
    """Stats for referral dashboard: fully registered referred_by counts + paid meetup attendances."""

    def _stats() -> dict[str, int]:
        with sqlite3.connect(DB_PATH) as db:
            row_total = db.execute(
                f"SELECT COUNT(*) FROM users WHERE {_REFERRAL_COUNT_COMPLETED_WHERE}",
                (referrer_user_id,),
            ).fetchone()
            total_referred = int(row_total[0]) if row_total else 0
            row_ok = db.execute(
                f"""
                SELECT COUNT(DISTINCT u.user_id)
                FROM users u
                INNER JOIN meetup_attendances m ON m.user_id = u.user_id
                WHERE {_REFERRAL_COUNT_COMPLETED_WHERE_U}
                """,
                (referrer_user_id,),
            ).fetchone()
            successful_meetups = int(row_ok[0]) if row_ok else 0
            total_earned = successful_meetups * REFERRER_MEETUP_REWARD_TOMAN
            return {
                "total_referred": total_referred,
                "successful_meetups": successful_meetups,
                "total_earned": total_earned,
            }

    return await asyncio.to_thread(_stats)


def _tehran_month_start_end_sql_bounds() -> tuple[str, str]:
    """Current calendar month [start, end) as local strings for Asia/Tehran (SQLite TEXT compare)."""
    tz = ZoneInfo("Asia/Tehran")
    now = datetime.now(tz)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if now.month == 12:
        end = start.replace(year=now.year + 1, month=1)
    else:
        end = start.replace(month=now.month + 1)
    return start.strftime("%Y-%m-%d %H:%M:%S"), end.strftime("%Y-%m-%d %H:%M:%S")


async def get_top_inviter_of_month() -> dict[str, int | str] | None:
    """
    Top inviter in the current (Asia/Tehran) month by count of ۲۰k referral bonuses
    earned (first paid meetup registration of each referred user in that month).
    """
    start_s, end_s = _tehran_month_start_end_sql_bounds()

    def _top() -> dict[str, int | str] | None:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                WITH first_reg AS (
                    SELECT user_id, MIN(created_at) AS first_at
                    FROM registrations
                    WHERE COALESCE(status, 'active') = 'active'
                    GROUP BY user_id
                )
                SELECT
                    COALESCE(u.referred_by_id, u.referred_by, u.invited_by) AS referrer_id,
                    COUNT(*) AS month_count
                FROM users u
                INNER JOIN first_reg fr ON fr.user_id = u.user_id
                WHERE u.referral_reward_paid = 1
                  AND COALESCE(u.referred_by_id, u.referred_by, u.invited_by) IS NOT NULL
                  AND COALESCE(u.referred_by_id, u.referred_by, u.invited_by) != u.user_id
                  AND fr.first_at >= ?
                  AND fr.first_at < ?
                GROUP BY COALESCE(u.referred_by_id, u.referred_by, u.invited_by)
                ORDER BY month_count DESC, 1 ASC
                LIMIT 1
                """,
                (start_s, end_s),
            ).fetchone()
            if not row:
                return None
            referrer_id = int(row[0])
            month_count = int(row[1])
            if month_count <= 0:
                return None
            name_row = db.execute(
                "SELECT full_name, username FROM users WHERE user_id = ?",
                (referrer_id,),
            ).fetchone()
            raw_name = ""
            if name_row:
                raw_name = (name_row[0] or "").strip() or (name_row[1] or "").strip()
            display_name = raw_name or "کاربر"
            return {
                "referrer_id": referrer_id,
                "full_name": display_name,
                "month_invite_count": month_count,
                "total_earnings_toman": month_count * REFERRER_MEETUP_REWARD_TOMAN,
            }

    return await asyncio.to_thread(_top)


async def get_user_referral_stats(user_id: int) -> dict[str, int]:
    """Invite counts and referral bonus earnings for dashboard / games menu."""

    def _stats() -> dict[str, int]:
        with sqlite3.connect(DB_PATH) as db:
            row_total = db.execute(
                f"SELECT COUNT(*) FROM users WHERE {_REFERRAL_COUNT_COMPLETED_WHERE}",
                (user_id,),
            ).fetchone()
            total_completed = int(row_total[0]) if row_total else 0
            row_paid = db.execute(
                """
                SELECT COUNT(*)
                FROM users
                WHERE referral_reward_paid = 1
                  AND COALESCE(referred_by_id, referred_by, invited_by) = ?
                """,
                (user_id,),
            ).fetchone()
            paid_referrals = int(row_paid[0]) if row_paid else 0
            return {
                "invite_count": total_completed,
                "paid_referrals": paid_referrals,
                "earnings_toman": paid_referrals * REFERRER_MEETUP_REWARD_TOMAN,
            }

    return await asyncio.to_thread(_stats)


async def record_meetup_attendance(user_id: int, meetup_id: int) -> None:
    """Persist paid/attended meetup for a user (call from payment flow when 20k reward applies)."""

    def _ins() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                INSERT OR IGNORE INTO meetup_attendances (user_id, meetup_id)
                VALUES (?, ?)
                """,
                (user_id, meetup_id),
            )
            db.execute(
                """
                INSERT INTO meetup_registrations (user_id, meetup_id, paid)
                VALUES (?, ?, 1)
                ON CONFLICT(user_id, meetup_id) DO UPDATE SET paid = 1
                """,
                (user_id, meetup_id),
            )
            db.commit()

    await asyncio.to_thread(_ins)


async def upsert_meetup_registration_interest(user_id: int, meetup_id: int) -> None:
    """Record that the user started a booking (pending payment)."""

    def _run() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                INSERT INTO meetup_registrations (user_id, meetup_id, paid)
                VALUES (?, ?, 0)
                ON CONFLICT(user_id, meetup_id) DO NOTHING
                """,
                (user_id, meetup_id),
            )
            db.commit()

    await asyncio.to_thread(_run)


async def mark_meetup_registration_paid(user_id: int, meetup_id: int) -> None:
    """Call from payment success handler so meetups appear under پیش‌رو / تاریخچه."""

    def _run() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                INSERT INTO meetup_registrations (user_id, meetup_id, paid)
                VALUES (?, ?, 1)
                ON CONFLICT(user_id, meetup_id) DO UPDATE SET paid = 1
                """,
                (user_id, meetup_id),
            )
            db.commit()

    await asyncio.to_thread(_run)


async def count_user_meetup_registrations(user_id: int) -> int:
    def _count() -> int:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT COUNT(*) FROM meetup_registrations WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return int(row[0]) if row else 0

    return await asyncio.to_thread(_count)


async def user_has_meetup_registration(user_id: int, meetup_id: int) -> bool:
    def _q() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                SELECT 1
                FROM registrations
                WHERE user_id = ? AND meetup_id = ? AND COALESCE(status, 'active') = 'active'
                LIMIT 1
                """,
                (user_id, meetup_id),
            ).fetchone()
            return row is not None

    return await asyncio.to_thread(_q)


async def get_user_meetups_upcoming_and_past(user_id: int) -> tuple[list[dict], list[dict]]:
    """Paid registrations for confirmed meetups, split by parsed start vs now."""

    def _get() -> tuple[list[dict], list[dict]]:
        now = datetime.now()
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT m.*
                FROM registrations r
                INNER JOIN meetups m ON m.id = r.meetup_id
                WHERE r.user_id = ?
                  AND COALESCE(r.status, 'active') = 'active'
                  AND m.status = 'confirmed'
                """,
                (user_id,),
            ).fetchall()

        data = [dict(row) for row in rows]
        upcoming: list[dict] = []
        past: list[dict] = []
        for item in data:
            parsed_dt = _parse_meetup_datetime(str(item.get("datetime_str", "")))
            if not parsed_dt:
                continue
            item["_parsed_dt"] = parsed_dt
            if parsed_dt > now:
                upcoming.append(item)
            else:
                past.append(item)

        upcoming.sort(key=lambda x: x["_parsed_dt"])
        past.sort(key=lambda x: x["_parsed_dt"], reverse=True)
        for item in upcoming + past:
            item.pop("_parsed_dt", None)
        return upcoming, past

    return await asyncio.to_thread(_get)


def _commission_pct_for_level(level: str | None) -> float:
    lv = (level or "").strip().lower()
    if lv == "gold":
        return 0.70
    if lv == "silver":
        return 0.60
    return 0.50


async def get_organizer_upgrade_progress(organizer_id: int) -> dict[str, float]:
    def _get() -> dict[str, float]:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                SELECT COUNT(*)
                FROM meetups
                WHERE organizer_id = ? AND status = 'completed'
                """,
                (organizer_id,),
            ).fetchone()
            completed_meetups = int(row[0]) if row else 0

            row_avg = db.execute(
                """
                SELECT AVG(r.rating)
                FROM meetup_ratings r
                INNER JOIN meetups m ON m.id = r.meetup_id
                WHERE m.organizer_id = ? AND m.status = 'completed'
                """,
                (organizer_id,),
            ).fetchone()
            avg_rating = float(row_avg[0]) if row_avg and row_avg[0] is not None else 0.0

            return {
                "completed_meetups": completed_meetups,
                "avg_rating": avg_rating,
            }

    return await asyncio.to_thread(_get)


async def get_organizer_dashboard_metrics(
    organizer_id: int,
    organizer_level: str | None,
) -> dict[str, float]:
    def _get() -> dict[str, float]:
        with sqlite3.connect(DB_PATH) as db:
            row_meetups = db.execute(
                """
                SELECT COUNT(*)
                FROM meetups
                WHERE organizer_id = ? AND status = 'completed'
                """,
                (organizer_id,),
            ).fetchone()
            completed_meetups = int(row_meetups[0]) if row_meetups else 0

            row_participants = db.execute(
                """
                SELECT COUNT(*)
                FROM registrations r
                INNER JOIN meetups m ON m.id = r.meetup_id
                WHERE m.organizer_id = ?
                  AND m.status = 'completed'
                  AND COALESCE(r.status, 'active') = 'active'
                """,
                (organizer_id,),
            ).fetchone()
            total_participants = int(row_participants[0]) if row_participants else 0

            row_gross = db.execute(
                """
                SELECT COALESCE(SUM(r.paid_price), 0)
                FROM registrations r
                INNER JOIN meetups m ON m.id = r.meetup_id
                WHERE m.organizer_id = ?
                  AND m.status = 'completed'
                  AND COALESCE(r.status, 'active') = 'active'
                """,
                (organizer_id,),
            ).fetchone()
            gross_revenue = int(row_gross[0]) if row_gross and row_gross[0] is not None else 0
            commission_pct = _commission_pct_for_level(organizer_level)
            total_revenue = int(round(gross_revenue * commission_pct))

            row_avg = db.execute(
                """
                SELECT AVG(r.rating)
                FROM meetup_ratings r
                INNER JOIN meetups m ON m.id = r.meetup_id
                WHERE m.organizer_id = ? AND m.status = 'completed'
                """,
                (organizer_id,),
            ).fetchone()
            avg_rating = float(row_avg[0]) if row_avg and row_avg[0] is not None else 0.0

            return {
                "completed_meetups": completed_meetups,
                "total_participants": total_participants,
                "total_revenue": total_revenue,
                "avg_rating": avg_rating,
            }

    return await asyncio.to_thread(_get)


async def get_user_registration_status(user_id: int) -> bool:
    """Lightweight registration flag (single column); prefer this over get_user when only ID verification matters."""

    def _status() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT is_registered FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return bool(row[0]) if row else False

    return await asyncio.to_thread(_status)


async def update_user_registration(
    user_id: int,
    full_name: str,
    phone: str,
    age: int | str,
    gender: str,
    province: str,
    referred_by: int | None = None,
) -> None:
    def _update() -> None:
        created_stamp = datetime.now().isoformat(timespec="seconds")
        with sqlite3.connect(DB_PATH) as db:
            safe_referred_by = referred_by
            if safe_referred_by is not None and int(safe_referred_by) == int(user_id):
                safe_referred_by = None
            if safe_referred_by is not None:
                db.execute(
                    """
                    UPDATE users
                    SET full_name = ?,
                        phone_number = ?,
                        age = ?,
                        gender = ?,
                        province = ?,
                        is_registered = 1,
                        referred_by = ?,
                        referred_by_id = ?,
                        invited_by = ?,
                        created_at = COALESCE(NULLIF(TRIM(created_at), ''), ?)
                    WHERE user_id = ?
                    """,
                    (
                        full_name,
                        phone,
                        age,
                        gender,
                        province,
                        safe_referred_by,
                        safe_referred_by,
                        safe_referred_by,
                        created_stamp,
                        user_id,
                    ),
                )
                db.execute(
                    "UPDATE users SET xp = COALESCE(xp, 0) + 10 WHERE user_id = ?",
                    (safe_referred_by,),
                )
            else:
                db.execute(
                    """
                    UPDATE users
                    SET full_name = ?,
                        phone_number = ?,
                        age = ?,
                        gender = ?,
                        province = ?,
                        is_registered = 1,
                        created_at = COALESCE(NULLIF(TRIM(created_at), ''), ?)
                    WHERE user_id = ?
                    """,
                    (full_name, phone, age, gender, province, created_stamp, user_id),
                )
            db.commit()

    await asyncio.to_thread(_update)


async def update_user_profile_fields(
    user_id: int,
    *,
    full_name: str | None = None,
    age: int | str | None = None,
    gender: str | None = None,
    province: str | None = None,
    relationship_status: str | None = None,
) -> None:
    assignments: list[str] = []
    params: list[object] = []
    if full_name is not None:
        assignments.append("full_name = ?")
        params.append(full_name)
    if age is not None:
        assignments.append("age = ?")
        params.append(age)
    if gender is not None:
        assignments.append("gender = ?")
        params.append(gender)
    if province is not None:
        assignments.append("province = ?")
        params.append(province)
    if relationship_status is not None:
        assignments.append("relationship_status = ?")
        params.append(relationship_status)
    if not assignments:
        return

    def _update() -> None:
        q = f"UPDATE users SET {', '.join(assignments)} WHERE user_id = ?"
        with sqlite3.connect(DB_PATH) as db:
            db.execute(q, (*params, user_id))
            db.commit()

    await asyncio.to_thread(_update)


async def add_meetup(
    organizer_id: int,
    photo_id: str,
    title: str,
    category: str,
    description: str,
    capacity: int,
    gender_pref: str,
    age_limit: str,
    area: str,
    datetime_str: str,
    price: int,
) -> int:
    def _add() -> int:
        with sqlite3.connect(DB_PATH) as db:
            cursor = db.execute(
                """
                INSERT INTO meetups (
                    organizer_id,
                    photo_id,
                    title,
                    category,
                    description,
                    capacity,
                    gender_pref,
                    age_limit,
                    area,
                    datetime_str,
                    price
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    organizer_id,
                    photo_id,
                    title,
                    category,
                    description,
                    capacity,
                    gender_pref,
                    age_limit,
                    area,
                    datetime_str,
                    price,
                ),
            )
            db.commit()
            return int(cursor.lastrowid)

    return await asyncio.to_thread(_add)


async def create_meetup_engine(
    organizer_id: int,
    title: str,
    photo_id: str,
    start_date: str,
    end_date: str,
    datetime_str: str,
    end_time: str,
    category: str,
    area: str,
    gender_filter: str,
    capacity: int,
    early_bird_price: int,
    early_bird_limit: int,
    regular_price: int,
    price_male: int,
    price_female: int,
    description: str,
    exact_location: str,
    gender_balance_required: int = 0,
    age_limit: str | None = None,
    province_name: str | None = None,
) -> int:
    def _create() -> int:
        province_value = str(province_name or "").strip()
        age_limit_value = str(age_limit or "بدون محدودیت").strip()
        with sqlite3.connect(DB_PATH) as db:
            cur = db.execute(
                """
                INSERT INTO meetups (
                    organizer_id, photo_id, title, category, description, capacity,
                    gender_pref, gender_filter, age_limit, area, start_date, end_date, datetime_str, end_time,
                    price, price_male, price_female, status, province,
                    early_bird_price, early_bird_limit, regular_price, gender_balance_required, total_collected, is_pinned, pinned_until,
                    exact_location
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_approval', ?, ?, ?, ?, ?, 0, 0, NULL, ?)
                """,
                (
                    organizer_id,
                    photo_id,
                    title,
                    category,
                    description,
                    int(capacity),
                    "هر دو",
                    gender_filter,
                    age_limit_value,
                    area,
                    start_date,
                    end_date,
                    datetime_str,
                    end_time,
                    int(regular_price),
                    int(price_male),
                    int(price_female),
                    province_value,
                    int(early_bird_price),
                    int(early_bird_limit),
                    int(regular_price),
                    int(gender_balance_required),
                    exact_location,
                ),
            )
            db.commit()
            return int(cur.lastrowid)

    return await asyncio.to_thread(_create)


async def get_meetup_by_id(meetup_id: int) -> dict | None:
    def _get() -> dict | None:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                """
                SELECT
                    m.*,
                    (
                        SELECT AVG(rv.rating)
                        FROM reviews rv
                        WHERE rv.organizer_id = m.organizer_id
                    ) AS organizer_avg_rating
                FROM meetups m
                WHERE m.id = ?
                """,
                (meetup_id,),
            ).fetchone()
            return dict(row) if row else None

    return await asyncio.to_thread(_get)


async def get_due_meetups_for_survey(hours_after: int = 5) -> list[dict]:
    def _get() -> list[dict]:
        now = datetime.now()
        due_before = now - timedelta(hours=hours_after)
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT id, organizer_id, title, datetime_str, start_date, end_date, end_time, status, survey_sent
                FROM meetups
                WHERE survey_sent = 0 AND status IN ('active', 'confirmed', 'completed')
                """
            ).fetchall()
        result: list[dict] = []
        for row in rows:
            item = dict(row)
            datetime_str = str(item.get("datetime_str", "")).strip()
            fallback_dt = _parse_meetup_datetime(datetime_str)
            end_time = str(item.get("end_time") or "").strip()
            end_date = str(item.get("end_date") or "").strip()
            if not end_date:
                end_date = str(item.get("start_date") or (datetime_str.split(" ", maxsplit=1)[0] if datetime_str else "")).strip()
            end_dt: datetime | None = None
            if end_date and end_time:
                end_dt = _parse_meetup_datetime(f"{end_date} {end_time}")
            if end_dt is None:
                end_dt = fallback_dt
            if not end_dt:
                continue
            if end_dt <= due_before:
                result.append(item)
        return result

    return await asyncio.to_thread(_get)


async def get_paid_registration_user_ids(meetup_id: int) -> list[int]:
    def _get() -> list[int]:
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute(
                """
                SELECT DISTINCT user_id
                FROM registrations
                WHERE meetup_id = ? AND COALESCE(status, 'active') = 'active'
                """,
                (meetup_id,),
            ).fetchall()
            return [int(row[0]) for row in rows]

    return await asyncio.to_thread(_get)


async def user_has_paid_registration(user_id: int, meetup_id: int) -> bool:
    def _has() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                SELECT 1
                FROM registrations
                WHERE user_id = ? AND meetup_id = ?
                LIMIT 1
                """,
                (user_id, meetup_id),
            ).fetchone()
            return row is not None

    return await asyncio.to_thread(_has)


async def mark_meetup_survey_sent(meetup_id: int) -> None:
    def _mark() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute("UPDATE meetups SET survey_sent = 1 WHERE id = ?", (meetup_id,))
            db.commit()

    await asyncio.to_thread(_mark)


async def upsert_review_rating(
    meetup_id: int,
    user_id: int,
    organizer_id: int,
    rating: int,
) -> None:
    def _upsert() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                INSERT INTO reviews (meetup_id, user_id, organizer_id, rating)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(meetup_id, user_id)
                DO UPDATE SET rating = excluded.rating, organizer_id = excluded.organizer_id
                """,
                (meetup_id, user_id, organizer_id, rating),
            )
            db.execute(
                """
                INSERT INTO meetup_ratings (user_id, meetup_id, rating)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id, meetup_id) DO UPDATE SET rating = excluded.rating
                """,
                (user_id, meetup_id, rating),
            )
            db.commit()

    await asyncio.to_thread(_upsert)


async def update_review_comment(meetup_id: int, user_id: int, comment: str) -> None:
    def _update() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                UPDATE reviews
                SET comment = ?
                WHERE meetup_id = ? AND user_id = ?
                """,
                (comment, meetup_id, user_id),
            )
            db.commit()

    await asyncio.to_thread(_update)


async def get_organizer_average_rating(organizer_id: int) -> float:
    def _get() -> float:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                SELECT AVG(rating)
                FROM reviews
                WHERE organizer_id = ?
                """,
                (organizer_id,),
            ).fetchone()
            if not row or row[0] is None:
                return 0.0
            return float(row[0])

    return await asyncio.to_thread(_get)


async def update_meetup_status(meetup_id: int, status: str) -> None:
    def _update() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "UPDATE meetups SET status = ? WHERE id = ?",
                (status, meetup_id),
            )
            db.commit()

    await asyncio.to_thread(_update)


async def get_all_users() -> list[int]:
    def _get_all() -> list[int]:
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute("SELECT user_id FROM users").fetchall()
            return [int(row[0]) for row in rows]

    return await asyncio.to_thread(_get_all)


async def get_all_registered_user_ids() -> list[int]:
    """User IDs with completed registration (same criterion as group VERIFIED_CACHE warmup)."""

    def _fetch() -> list[int]:
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute(
                "SELECT user_id FROM users WHERE COALESCE(is_registered, 0) = 1"
            ).fetchall()
            return [int(row[0]) for row in rows]

    return await asyncio.to_thread(_fetch)


async def get_filtered_users(
    gender: str | None = None,
    status: str | None = None,
    age_range: str | None = None,
) -> list[int]:
    """
    Registered, non-banned users matching ASL/profile filters.

    ``gender``: ``'پسر'`` / ``'دختر'`` (matches stored ``مرد 👨`` / ``زن 👩`` and legacy variants).
    ``status``: ``'سینگل'`` / ``'رل'`` / ``'نامشخص'`` (matches reply-keyboard strings ``سینگل 🕊``,
    ``در رابطه 💍``, and unknown / empty / ``نامشخص``).
    ``age_range``: same bracket labels as meetup age-limit UI — ``'۱۸ تا ۲۵ سال'``, ``'۲۶ تا ۳۹ سال'``,
    ``'۴۰ سال به بالا'`` — applied to numeric ``users.age`` (ASL collects integer age).
    """

    def _fetch() -> list[int]:
        conditions = [
            "COALESCE(is_registered, 0) = 1",
            "COALESCE(is_banned, 0) = 0",
        ]
        params: list[Any] = []

        if gender == "پسر":
            conditions.append(
                "("
                "TRIM(COALESCE(gender, '')) IN ('مرد 👨', 'مرد') "
                "OR LOWER(TRIM(COALESCE(gender, ''))) IN ('male', 'm')"
                ")"
            )
        elif gender == "دختر":
            conditions.append(
                "("
                "TRIM(COALESCE(gender, '')) IN ('زن 👩', 'زن') "
                "OR LOWER(TRIM(COALESCE(gender, ''))) IN ('female', 'f')"
                ")"
            )

        if status == "سینگل":
            conditions.append(
                "("
                "TRIM(COALESCE(relationship_status, '')) IN ('سینگل 🕊', 'سینگل') "
                "OR TRIM(COALESCE(relationship_status, '')) LIKE 'سینگل%'"
                ")"
            )
        elif status == "رل":
            conditions.append(
                "("
                "TRIM(COALESCE(relationship_status, '')) IN ('در رابطه 💍', 'در رابطه') "
                "OR TRIM(COALESCE(relationship_status, '')) LIKE 'در رابطه%'"
                ")"
            )
        elif status == "نامشخص":
            conditions.append(
                "("
                "relationship_status IS NULL "
                "OR TRIM(COALESCE(relationship_status, '')) = '' "
                "OR TRIM(COALESCE(relationship_status, '')) IN ('نامشخص', 'نامشخص 🤐')"
                ")"
            )

        if age_range == "۱۸ تا ۲۵ سال":
            conditions.append("age IS NOT NULL AND age BETWEEN 18 AND 25")
        elif age_range == "۲۶ تا ۳۹ سال":
            conditions.append("age IS NOT NULL AND age BETWEEN 26 AND 39")
        elif age_range == "۴۰ سال به بالا":
            conditions.append("age IS NOT NULL AND age >= 40")

        where_sql = " AND ".join(conditions)
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute(
                f"SELECT user_id FROM users WHERE {where_sql} ORDER BY user_id",
                params,
            ).fetchall()
            return [int(row[0]) for row in rows]

    return await asyncio.to_thread(_fetch)


async def get_upcoming_meetups(limit: int = 6, offset: int = 0) -> list[dict]:
    def _get() -> list[dict]:
        now = datetime.now()
        today_j = jdatetime.date.fromgregorian(date=now.date()).strftime("%Y/%m/%d")
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT m.*, u.full_name AS organizer_name
                FROM meetups m
                LEFT JOIN users u ON u.user_id = m.organizer_id
                WHERE m.status = 'approved'
                  AND COALESCE(m.start_date, SUBSTR(m.datetime_str, 1, 10)) >= ?
                ORDER BY m.is_featured DESC,
                         COALESCE(m.start_date, SUBSTR(m.datetime_str, 1, 10)) ASC,
                         SUBSTR(m.datetime_str, 12, 5) ASC
                LIMIT ? OFFSET ?
                """
            , (today_j, int(limit), int(offset))).fetchall()

            result: list[dict] = []
            for row in rows:
                item = dict(row)
                parsed_dt = _parse_meetup_datetime(item.get("datetime_str", ""))
                if not parsed_dt:
                    continue
                if now <= parsed_dt:
                    pinned_until = str(item.get("pinned_until") or "")
                    item["is_pinned_effective"] = False
                    if int(item.get("is_pinned") or 0) == 1 and pinned_until:
                        try:
                            pin_dt = datetime.fromisoformat(pinned_until)
                            item["is_pinned_effective"] = pin_dt >= now
                        except ValueError:
                            item["is_pinned_effective"] = False
                    item["parsed_datetime"] = parsed_dt.isoformat()
                    result.append(item)

            return result

    return await asyncio.to_thread(_get)


def _is_meetup_active_status(status: str | None) -> bool:
    s = (status or "").strip().lower()
    return s in {"confirmed", "active"}


async def get_active_meetup_provinces() -> list[str]:
    def _get() -> list[str]:
        now = datetime.now()
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT province, datetime_str, status
                FROM meetups
                """
            ).fetchall()

        provinces: set[str] = set()
        for row in rows:
            item = dict(row)
            if not _is_meetup_active_status(str(item.get("status"))):
                continue
            dt = _parse_meetup_datetime(str(item.get("datetime_str", "")))
            if not dt or dt <= now:
                continue
            prov = str(item.get("province") or "").strip()
            if prov:
                provinces.add(prov)
        return sorted(provinces)

    return await asyncio.to_thread(_get)


async def get_active_meetups_by_province(province: str | None) -> list[dict]:
    def _get() -> list[dict]:
        now = datetime.now()
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT *
                FROM meetups
                """
            ).fetchall()

        result: list[dict] = []
        wanted = (province or "").strip()
        for row in rows:
            item = dict(row)
            if not _is_meetup_active_status(str(item.get("status"))):
                continue
            dt = _parse_meetup_datetime(str(item.get("datetime_str", "")))
            if not dt or dt <= now:
                continue
            prov = str(item.get("province") or "").strip()
            if wanted and prov != wanted:
                continue
            pinned_until = str(item.get("pinned_until") or "")
            item["is_pinned_effective"] = False
            if int(item.get("is_pinned") or 0) == 1 and pinned_until:
                try:
                    pin_dt = datetime.fromisoformat(pinned_until)
                    item["is_pinned_effective"] = pin_dt >= now
                except ValueError:
                    item["is_pinned_effective"] = False
            item["_parsed_datetime"] = dt
            result.append(item)

        result.sort(
            key=lambda x: (
                0 if x.get("is_pinned_effective") else 1,
                x["_parsed_datetime"],
            )
        )
        for item in result:
            item.pop("_parsed_datetime", None)
        return result

    return await asyncio.to_thread(_get)


async def get_all_active_meetups() -> list[dict]:
    """Current/future active meetups with organizer details for round-robin banners."""

    def _get() -> list[dict]:
        now = datetime.now()
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT
                    m.*,
                    (
                        SELECT AVG(rv.rating)
                        FROM reviews rv
                        WHERE rv.organizer_id = m.organizer_id
                    ) AS organizer_avg_rating,
                    (
                        SELECT COUNT(*)
                        FROM registrations r
                        WHERE r.meetup_id = m.id AND COALESCE(r.status, 'active') = 'active'
                    ) AS participants_count,
                    m.status,
                    u.full_name AS organizer_full_name,
                    u.username AS organizer_username
                FROM meetups m
                LEFT JOIN users u ON u.user_id = m.organizer_id
                WHERE m.status IN ('approved', 'active', 'confirmed')
                """
            ).fetchall()

        items: list[dict] = []
        for row in rows:
            item = dict(row)
            if not _is_meetup_active_status(str(item.get("status"))):
                continue
            dt = _parse_meetup_datetime(str(item.get("datetime_str", "")))
            if not dt or dt <= now:
                continue
            item["_parsed_datetime"] = dt
            items.append(item)

        items.sort(key=lambda x: (x["_parsed_datetime"], int(x.get("id") or 0)))
        for item in items:
            item.pop("_parsed_datetime", None)
        return items

    return await asyncio.to_thread(_get)


async def book_meetup_ticket(
    user_id: int,
    meetup_id: int,
    referrer_reward: int = 20_000,
) -> dict:
    def _book() -> dict:
        now = datetime.now()
        with sqlite3.connect(DB_PATH) as db:
            db.execute("BEGIN IMMEDIATE")
            db.row_factory = sqlite3.Row
            m = db.execute(
                "SELECT * FROM meetups WHERE id = ? AND status IN ('approved', 'active', 'confirmed')",
                (meetup_id,),
            ).fetchone()
            if not m:
                db.rollback()
                return {"ok": False, "reason": "not_found"}
            meetup = dict(m)
            if int(meetup.get("organizer_id") or 0) == int(user_id):
                db.rollback()
                return {"ok": False, "reason": "self_event"}
            parsed_dt = _parse_meetup_datetime(str(meetup.get("datetime_str", "")))
            if not parsed_dt or parsed_dt <= now:
                db.rollback()
                return {"ok": False, "reason": "expired"}
            exists = db.execute(
                """
                SELECT 1
                FROM registrations
                WHERE user_id = ? AND meetup_id = ? AND COALESCE(status, 'active') = 'active'
                LIMIT 1
                """,
                (user_id, meetup_id),
            ).fetchone()
            if exists:
                db.rollback()
                return {"ok": False, "reason": "already_joined"}

            paid_count_row = db.execute(
                "SELECT COUNT(*) FROM registrations WHERE meetup_id = ? AND COALESCE(status, 'active') = 'active'",
                (meetup_id,),
            ).fetchone()
            paid_count = int(paid_count_row[0]) if paid_count_row else 0
            capacity = int(meetup.get("capacity") or 0)
            if capacity > 0 and paid_count >= capacity:
                db.rollback()
                return {"ok": False, "reason": "full"}

            early_limit = int(meetup.get("early_bird_limit") or 0)
            early_price = int(meetup.get("early_bird_price") or meetup.get("price") or 0)
            regular_price = int(meetup.get("regular_price") or meetup.get("price") or early_price)
            base_price = early_price if paid_count < early_limit else regular_price

            u = db.execute(
                """
                SELECT
                    wallet_balance,
                    COALESCE(referred_by_id, referred_by, invited_by) AS referred_by_any,
                    COALESCE(referral_reward_paid, 0) AS referral_reward_paid
                FROM users
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
            if not u:
                db.rollback()
                return {"ok": False, "reason": "user_not_found"}
            wallet_balance = int(u[0] or 0)
            referred_by = int(u[1]) if u[1] is not None else None
            referral_reward_paid = int(u[2] or 0)
            # Ticket price is fixed: early-bird or regular only (no stacked referral/ticket discount).
            charge_price = max(0, base_price)
            if wallet_balance < charge_price:
                db.rollback()
                return {"ok": False, "reason": "insufficient", "diff": charge_price - wallet_balance}

            new_user_wallet = wallet_balance - charge_price
            db.execute(
                "UPDATE users SET wallet_balance = ? WHERE user_id = ?",
                (new_user_wallet, user_id),
            )
            db.execute(
                "UPDATE users SET xp = COALESCE(xp, 0) + 20 WHERE user_id = ?",
                (user_id,),
            )
            referral_reward_paid_now = False
            if referred_by and referred_by != user_id and referral_reward_paid == 0:
                db.execute(
                    "UPDATE users SET wallet_balance = wallet_balance + ? WHERE user_id = ?",
                    (int(referrer_reward), referred_by),
                )
                db.execute(
                    "UPDATE users SET xp = COALESCE(xp, 0) + 20 WHERE user_id = ?",
                    (referred_by,),
                )
                db.execute(
                    "UPDATE users SET referral_reward_paid = 1 WHERE user_id = ?",
                    (user_id,),
                )
                referral_reward_paid_now = True
            db.execute(
                """
                INSERT INTO registrations (user_id, meetup_id, paid_price, cashback_amount)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, meetup_id, charge_price, 0),
            )
            db.execute(
                """
                INSERT INTO meetup_registrations (user_id, meetup_id, paid)
                VALUES (?, ?, 1)
                ON CONFLICT(user_id, meetup_id) DO UPDATE SET paid = 1
                """,
                (user_id, meetup_id),
            )
            db.execute(
                """
                INSERT INTO meetup_attendances (user_id, meetup_id)
                VALUES (?, ?)
                ON CONFLICT(user_id, meetup_id) DO NOTHING
                """,
                (user_id, meetup_id),
            )
            db.execute(
                "UPDATE meetups SET total_collected = COALESCE(total_collected, 0) + ? WHERE id = ?",
                (charge_price, meetup_id),
            )
            db.commit()
            return {
                "ok": True,
                "base_price": base_price,
                "charged_price": charge_price,
                "invited_discount": 0,
                "referrer_id": referred_by,
                "referral_reward_paid_now": referral_reward_paid_now,
                "organizer_id": int(meetup.get("organizer_id") or 0),
                "title": str(meetup.get("title") or ""),
            }

    return await asyncio.to_thread(_book)


async def get_meetup_paid_registrations_count(meetup_id: int) -> int:
    def _count() -> int:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT COUNT(*) FROM registrations WHERE meetup_id = ? AND COALESCE(status, 'active') = 'active'",
                (meetup_id,),
            ).fetchone()
            return int(row[0]) if row else 0

    return await asyncio.to_thread(_count)


async def get_organizer_confirmed_meetups_for_pinning(organizer_id: int) -> list[dict]:
    def _get() -> list[dict]:
        now = datetime.now()
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT id, title, datetime_str, is_featured
                FROM meetups
                WHERE organizer_id = ? AND status IN ('approved', 'active', 'confirmed')
                """,
                (organizer_id,),
            ).fetchall()
            result: list[dict] = []
            for row in rows:
                item = dict(row)
                dt = _parse_meetup_datetime(str(item.get("datetime_str", "")))
                if dt and dt > now:
                    item["_dt"] = dt
                    result.append(item)
            result.sort(key=lambda x: x["_dt"])
            for item in result:
                item.pop("_dt", None)
            return result

    return await asyncio.to_thread(_get)


async def feature_meetup_for_organizer(organizer_id: int, meetup_id: int) -> bool:
    def _feature() -> bool:
        now = datetime.now()
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                """
                SELECT id, datetime_str
                FROM meetups
                WHERE id = ? AND organizer_id = ? AND status IN ('approved', 'active', 'confirmed')
                """,
                (meetup_id, organizer_id),
            ).fetchone()
            if not row:
                return False
            dt = _parse_meetup_datetime(str(row["datetime_str"] or ""))
            if not dt or dt <= now:
                return False
            db.execute("UPDATE meetups SET is_featured = 1 WHERE id = ?", (meetup_id,))
            db.commit()
            return True

    return await asyncio.to_thread(_feature)


async def pin_meetup_for_days(organizer_id: int, meetup_id: int, days: int = 7) -> bool:
    def _pin() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT id FROM meetups WHERE id = ? AND organizer_id = ?",
                (meetup_id, organizer_id),
            ).fetchone()
            if not row:
                return False
            until = (datetime.now() + timedelta(days=days)).isoformat()
            db.execute(
                """
                UPDATE meetups
                SET is_pinned = 1, pinned_until = ?
                WHERE id = ?
                """,
                (until, meetup_id),
            )
            db.commit()
            return True

    return await asyncio.to_thread(_pin)


async def settle_due_meetups() -> int:
    def _settle() -> int:
        now = datetime.now()
        settled_count = 0
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT id, organizer_id, datetime_str, total_collected
                FROM meetups
                WHERE status = 'confirmed'
                """
            ).fetchall()
            for row in rows:
                item = dict(row)
                dt = _parse_meetup_datetime(str(item.get("datetime_str", "")))
                if not dt:
                    continue
                if now < dt + timedelta(days=7):
                    continue
                meetup_id = int(item["id"])
                organizer_id = int(item.get("organizer_id") or 0)
                if not organizer_id:
                    continue
                organizer = db.execute(
                    "SELECT organizer_level FROM users WHERE user_id = ?",
                    (organizer_id,),
                ).fetchone()
                level = str(organizer[0]) if organizer and organizer[0] is not None else "bronze"
                pct = _commission_pct_for_level(level)
                gross = int(item.get("total_collected") or 0)
                if gross <= 0:
                    row_gross = db.execute(
                        "SELECT COALESCE(SUM(paid_price), 0) FROM registrations WHERE meetup_id = ? AND COALESCE(status, 'active') = 'active'",
                        (meetup_id,),
                    ).fetchone()
                    gross = int(row_gross[0]) if row_gross and row_gross[0] is not None else 0
                share = int(round(gross * pct))
                db.execute(
                    """
                    UPDATE users
                    SET withdrawable_balance = COALESCE(withdrawable_balance, 0) + ?
                    WHERE user_id = ?
                    """,
                    (share, organizer_id),
                )
                db.execute("UPDATE meetups SET status = 'settled' WHERE id = ?", (meetup_id,))
                settled_count += 1
            db.commit()
        return settled_count

    return await asyncio.to_thread(_settle)


async def get_user_xp(user_id: int) -> int:
    def _get() -> int:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute("SELECT COALESCE(xp, 0) FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    return await asyncio.to_thread(_get)


async def add_user_xp(user_id: int, amount: int) -> None:
    def _add() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "UPDATE users SET xp = COALESCE(xp, 0) + ? WHERE user_id = ?",
                (int(amount), user_id),
            )
            db.commit()

    await asyncio.to_thread(_add)


async def join_waitlist(user_id: int, meetup_id: int) -> bool:
    def _join() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            try:
                db.execute(
                    "INSERT INTO waitlist (user_id, meetup_id) VALUES (?, ?)",
                    (user_id, meetup_id),
                )
                db.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    return await asyncio.to_thread(_join)


async def get_waitlist_user_ids(meetup_id: int) -> list[int]:
    def _get() -> list[int]:
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute(
                "SELECT user_id FROM waitlist WHERE meetup_id = ? ORDER BY id ASC",
                (meetup_id,),
            ).fetchall()
            return [int(r[0]) for r in rows]

    return await asyncio.to_thread(_get)


async def cancel_registration_with_refund(user_id: int, meetup_id: int) -> int | None:
    """Cancel active registration and refund 50%. Returns refund amount or None."""
    def _cancel() -> int | None:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                SELECT paid_price
                FROM registrations
                WHERE user_id = ? AND meetup_id = ? AND COALESCE(status, 'active') = 'active'
                LIMIT 1
                """,
                (user_id, meetup_id),
            ).fetchone()
            if not row:
                return None
            paid_price = int(row[0] or 0)
            refund = int(round(paid_price * 0.5))
            db.execute(
                """
                UPDATE registrations
                SET status = 'cancelled'
                WHERE user_id = ? AND meetup_id = ? AND COALESCE(status, 'active') = 'active'
                """,
                (user_id, meetup_id),
            )
            db.execute(
                "UPDATE users SET wallet_balance = COALESCE(wallet_balance, 0) + ? WHERE user_id = ?",
                (refund, user_id),
            )
            db.commit()
            return refund

    return await asyncio.to_thread(_cancel)


async def update_organizer_application(
    user_id: int,
    *,
    application_status: str | None = None,
    id_card_front_id: str | None = None,
    id_card_back_id: str | None = None,
    contract_video_id: str | None = None,
) -> None:
    def _update() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                UPDATE users
                SET application_status = COALESCE(?, application_status),
                    id_card_front_id = COALESCE(?, id_card_front_id),
                    id_card_back_id = COALESCE(?, id_card_back_id),
                    contract_video_id = COALESCE(?, contract_video_id)
                WHERE user_id = ?
                """,
                (
                    application_status,
                    id_card_front_id,
                    id_card_back_id,
                    contract_video_id,
                    user_id,
                ),
            )
            db.commit()

    await asyncio.to_thread(_update)


async def approve_organizer(
    user_id: int,
    *,
    organizer_level: str = "bronze",
    subscription_expiry: str,
) -> None:
    def _approve() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                UPDATE users
                SET is_organizer = 1,
                    organizer_level = ?,
                    application_status = 'approved',
                    subscription_expiry = ?
                WHERE user_id = ?
                """,
                (organizer_level, subscription_expiry, user_id),
            )
            db.commit()

    await asyncio.to_thread(_approve)


async def deactivate_organizer_subscription(user_id: int) -> None:
    def _deactivate() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                UPDATE users
                SET is_organizer = 0,
                    organizer_level = NULL,
                    subscription_expiry = NULL
                WHERE user_id = ?
                """,
                (user_id,),
            )
            db.commit()

    await asyncio.to_thread(_deactivate)


async def get_wallet_balance(user_id: int) -> int:
    def _get_balance() -> int:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT wallet_balance FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    return await asyncio.to_thread(_get_balance)


async def update_wallet_balance(user_id: int, new_balance: int) -> None:
    def _update_balance() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "UPDATE users SET wallet_balance = ? WHERE user_id = ?",
                (int(new_balance), user_id),
            )
            db.commit()

    await asyncio.to_thread(_update_balance)


async def get_pending_withdrawals_total(user_id: int) -> int:
    def _get_total() -> int:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                SELECT COALESCE(SUM(amount), 0)
                FROM withdrawal_requests
                WHERE user_id = ? AND status = 'pending'
                """,
                (user_id,),
            ).fetchone()
            return int(row[0]) if row else 0

    return await asyncio.to_thread(_get_total)


async def create_withdrawal_request(
    user_id: int,
    amount: int,
    card_number: str,
    sheba: str,
    account_name: str,
) -> int:
    def _create() -> int:
        with sqlite3.connect(DB_PATH) as db:
            cur = db.execute(
                """
                INSERT INTO withdrawal_requests (user_id, amount, card_number, sheba, account_name, status)
                VALUES (?, ?, ?, ?, ?, 'pending')
                """,
                (user_id, int(amount), card_number, sheba, account_name),
            )
            db.commit()
            return int(cur.lastrowid)

    return await asyncio.to_thread(_create)


async def mark_withdrawal_request_paid(user_id: int, amount: int) -> int | None:
    """Marks one pending request as paid and returns request id."""

    def _mark() -> int | None:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                SELECT id
                FROM withdrawal_requests
                WHERE user_id = ? AND amount = ? AND status = 'pending'
                ORDER BY id ASC
                LIMIT 1
                """,
                (user_id, int(amount)),
            ).fetchone()
            if not row:
                return None
            request_id = int(row[0])
            db.execute(
                """
                UPDATE withdrawal_requests
                SET status = 'paid', paid_at = datetime('now')
                WHERE id = ?
                """,
                (request_id,),
            )
            db.commit()
            return request_id

    return await asyncio.to_thread(_mark)


async def mark_withdrawal_request_rejected(user_id: int, amount: int) -> int | None:
    """Marks one pending request as rejected and returns request id."""

    def _mark() -> int | None:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                SELECT id
                FROM withdrawal_requests
                WHERE user_id = ? AND amount = ? AND status = 'pending'
                ORDER BY id ASC
                LIMIT 1
                """,
                (user_id, int(amount)),
            ).fetchone()
            if not row:
                return None
            request_id = int(row[0])
            db.execute(
                """
                UPDATE withdrawal_requests
                SET status = 'rejected'
                WHERE id = ?
                """,
                (request_id,),
            )
            db.commit()
            return request_id

    return await asyncio.to_thread(_mark)


async def get_withdrawal_request_by_id(request_id: int) -> dict | None:
    def _get() -> dict | None:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM withdrawal_requests WHERE id = ?",
                (int(request_id),),
            ).fetchone()
            return dict(row) if row else None

    return await asyncio.to_thread(_get)


async def mark_withdrawal_request_paid_by_id(request_id: int) -> bool:
    def _mark() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT 1 FROM withdrawal_requests WHERE id = ? AND status = 'pending'",
                (int(request_id),),
            ).fetchone()
            if not row:
                return False
            db.execute(
                """
                UPDATE withdrawal_requests
                SET status = 'paid', paid_at = datetime('now')
                WHERE id = ?
                """,
                (int(request_id),),
            )
            db.commit()
            return True

    return await asyncio.to_thread(_mark)


async def mark_withdrawal_request_rejected_by_id(request_id: int) -> bool:
    def _mark() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT 1 FROM withdrawal_requests WHERE id = ? AND status = 'pending'",
                (int(request_id),),
            ).fetchone()
            if not row:
                return False
            db.execute(
                """
                UPDATE withdrawal_requests
                SET status = 'rejected'
                WHERE id = ?
                """,
                (int(request_id),),
            )
            db.commit()
            return True

    return await asyncio.to_thread(_mark)


async def create_payment_transaction(
    user_id: int,
    amount_toman: int,
    purpose: str,
    meta: dict | None = None,
    authority: str | None = None,
) -> int:
    def _create() -> int:
        with sqlite3.connect(DB_PATH) as db:
            cur = db.execute(
                """
                INSERT INTO payment_transactions (user_id, amount_toman, purpose, meta, authority, status)
                VALUES (?, ?, ?, ?, ?, 'pending')
                """,
                (
                    int(user_id),
                    int(amount_toman),
                    str(purpose),
                    json.dumps(meta or {}, ensure_ascii=False),
                    authority,
                ),
            )
            db.commit()
            return int(cur.lastrowid)

    return await asyncio.to_thread(_create)


async def attach_authority_to_payment(txn_id: int, authority: str) -> None:
    def _update() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "UPDATE payment_transactions SET authority = ? WHERE id = ?",
                (str(authority), int(txn_id)),
            )
            db.commit()

    await asyncio.to_thread(_update)


async def get_payment_transaction_by_authority(authority: str) -> dict | None:
    def _get() -> dict | None:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM payment_transactions WHERE authority = ?",
                (str(authority),),
            ).fetchone()
            return dict(row) if row else None

    return await asyncio.to_thread(_get)


async def mark_payment_transaction_success(authority: str, ref_id: str) -> bool:
    def _mark() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT 1 FROM payment_transactions WHERE authority = ? AND status = 'pending'",
                (str(authority),),
            ).fetchone()
            if not row:
                return False
            db.execute(
                """
                UPDATE payment_transactions
                SET status = 'verified', ref_id = ?, verified_at = datetime('now')
                WHERE authority = ?
                """,
                (str(ref_id), str(authority)),
            )
            db.commit()
            return True

    return await asyncio.to_thread(_mark)


async def mark_payment_transaction_failed(authority: str) -> None:
    def _mark() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                """
                UPDATE payment_transactions
                SET status = CASE WHEN status = 'pending' THEN 'failed' ELSE status END
                WHERE authority = ?
                """,
                (str(authority),),
            )
            db.commit()

    await asyncio.to_thread(_mark)


async def get_last_ticket_time(user_id: int) -> datetime | None:
    def _get() -> datetime | None:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT last_ticket_time FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if not row or not row[0]:
                return None
            try:
                return datetime.fromisoformat(str(row[0]))
            except ValueError:
                return None

    return await asyncio.to_thread(_get)


async def set_last_ticket_time(user_id: int) -> None:
    now_iso = datetime.now().isoformat()

    def _set() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "UPDATE users SET last_ticket_time = ? WHERE user_id = ?",
                (now_iso, user_id),
            )
            db.commit()

    await asyncio.to_thread(_set)
