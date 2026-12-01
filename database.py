"""Read and write the database.

The rest of the app calls these functions instead of writing SQL in the
page code. Each function saves its change immediately.

On a laptop the data lives in one SQLite file. When DATABASE_URL is set
(for example to a Supabase database), the same SQL runs on PostgreSQL
instead. The SQL below is written so it works on both.
"""

import json
import os
import sqlite3

from flask import g

import config

POSTGRES = bool(config.DATABASE_URL)

# Columns a normal update is allowed to touch. This avoids accidentally
# overwriting the password or the study group.
USER_FIELDS = {
    "avatar_id",
    "owned_items",
    "equipped_items",
    "xp",
    "level",
    "coins",
    "streak_current",
    "streak_max",
    "last_active_date",
    "streak_freeze_count",
    "color_mode",
    "game_theme",
    "banner_key",
    "title_key",
    "pinned_badges",
}

TASK_FIELDS = {"title", "notes", "due_date", "reminder_time", "repeat_rule"}

DAY_FIELDS = {
    "status",
    "active_seconds",
    "timer_started_at",
    "completed_at",
    "coins_awarded",
    "reminder_dismissed",
}


# Columns added after the first version. CREATE TABLE IF NOT EXISTS does not
# change a table that is already there, so older databases get them here.
NEW_COLUMNS = [
    ("users", "recovery_hash", "TEXT"),
    ("users", "color_mode", "TEXT NOT NULL DEFAULT 'system'"),
    ("users", "game_theme", "TEXT NOT NULL DEFAULT 'galaxy'"),
    ("quest_claims", "coins", "INTEGER NOT NULL DEFAULT 25"),
    ("users", "banner_key", "TEXT NOT NULL DEFAULT 'starlight'"),
    ("users", "title_key", "TEXT NOT NULL DEFAULT ''"),
    ("users", "pinned_badges", "TEXT NOT NULL DEFAULT ''"),
    ("users", "email", "TEXT"),
]


_pool = None


def _postgres_pool():
    """Open PostgreSQL connections, kept and reused from one page load to the next.

    Opening a new connection takes several trips to Supabase (encryption and
    the password check), so reusing one makes every page after the first faster.
    """
    global _pool
    if _pool is None:
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        _pool = ConnectionPool(
            config.DATABASE_URL,
            min_size=1,
            max_size=5,
            # autocommit saves each statement at once, the way the SQLite code
            # expects. prepare_threshold=None because Supabase's connection
            # pooler cannot keep prepared statements between requests.
            kwargs={"autocommit": True, "prepare_threshold": None,
                    "row_factory": dict_row, "connect_timeout": 10},
            # A connection left idle can be closed by Supabase. This quick check
            # swaps it for a fresh one before a page uses it.
            check=ConnectionPool.check_connection,
            max_idle=300,
        )
    return _pool


def _postgres_tables(connection):
    rows = connection.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY table_name"
    ).fetchall()
    return [row["table_name"] for row in rows]


def _read_schema():
    with open(os.path.join(config.BASE_DIR, "schema.sql"), encoding="utf-8") as handle:
        return handle.read()


def init_db():
    """Create the database, any missing tables, and any missing columns."""
    if POSTGRES:
        _init_postgres()
        return
    folder = os.path.dirname(config.DATABASE_PATH)
    os.makedirs(folder, exist_ok=True)
    connection = sqlite3.connect(config.DATABASE_PATH)
    connection.executescript(_read_schema())
    for table, column, kind in NEW_COLUMNS:
        existing = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
        if column not in existing:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
    # Made here, not in schema.sql, because older databases only get the
    # email column from the loop above. Accounts from before emails were
    # required have none, and SQLite lets any number of rows leave it empty.
    connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users (email)")
    connection.commit()
    connection.close()


def _init_postgres():
    # schema.sql is written for SQLite. PostgreSQL numbers new rows with SERIAL
    # instead of AUTOINCREMENT, and everything else in the file is the same.
    statements = [_read_schema().replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")]
    statements += [f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {kind};"
                   for table, column, kind in NEW_COLUMNS]
    statements.append("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users (email);")
    # Supabase also offers every table in the public schema through its web
    # API. Row level security with no rules closes that door to everyone.
    # This app logs in as the tables' owner, so it can still read and write.
    statements.append("""
        DO $$
        DECLARE name text;
        BEGIN
            FOR name IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND NOT rowsecurity LOOP
                EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', name);
            END LOOP;
        END $$;
    """)
    # Sent as one batch: each trip to Supabase takes time, and this runs every
    # time Vercel starts the site.
    with _postgres_pool().connection() as connection:
        connection.execute("\n".join(statements))


def get_db():
    """The database connection for this web request."""
    if "db" not in g:
        if POSTGRES:
            g.db = _postgres_pool().getconn()
        else:
            connection = sqlite3.connect(config.DATABASE_PATH)
            connection.row_factory = sqlite3.Row
            # Needed so deleting a task also deletes its daily rows.
            connection.execute("PRAGMA foreign_keys = ON")
            g.db = connection
    return g.db


def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is None:
        return
    if POSTGRES:
        # Back to the pool for the next page load, instead of closing it.
        _postgres_pool().putconn(connection)
    else:
        connection.close()


def _execute(sql, params=()):
    # SQLite marks each value with ?, PostgreSQL with %s. A real % in the SQL,
    # such as in LIKE 'custom_%', is written %% for PostgreSQL.
    if POSTGRES:
        sql = sql.replace("%", "%%").replace("?", "%s")
    return get_db().execute(sql, params)


def _one(sql, params=()):
    row = _execute(sql, params).fetchone()
    return dict(row) if row else None


def _all(sql, params=()):
    rows = _execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def _run(sql, params=()):
    cursor = _execute(sql, params)
    get_db().commit()
    return cursor


def _insert(sql, params):
    """Run an INSERT and return the new row's id."""
    row = _execute(sql + " RETURNING id", params).fetchone()
    get_db().commit()
    return row["id"]


def _integrity_errors():
    """The errors raised when a UNIQUE rule stops an insert."""
    if POSTGRES:
        import psycopg

        return (psycopg.IntegrityError,)
    return (sqlite3.IntegrityError,)


def create_user(username, email, password_hash, condition, created_at):
    """password_hash is empty for accounts made with Google and no password."""
    user_id = _insert(
        """
        INSERT INTO users (username, email, password_hash, condition, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (username, email, password_hash, condition, created_at),
    )
    return user_by_id(user_id)


def user_by_id(user_id):
    return _one("SELECT * FROM users WHERE id = ?", (user_id,))


def user_by_username(username):
    # Names are compared without caring about capital letters.
    return _one("SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (username,))


def user_by_email(email):
    # Emails are saved in lower case, so a plain match is enough.
    return _one("SELECT * FROM users WHERE email = ?", (email,))


# ---------- Email codes ----------


def add_email_code(email, purpose, code_hash, created_at, expires_at):
    _run(
        """
        INSERT INTO email_codes (email, purpose, code_hash, created_at, expires_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (email, purpose, code_hash, created_at, expires_at),
    )


def latest_email_code(email, purpose):
    """The newest code for this email and job. Older codes stop counting once a new one is sent."""
    return _one(
        "SELECT * FROM email_codes WHERE email = ? AND purpose = ? ORDER BY id DESC LIMIT 1",
        (email, purpose),
    )


def email_codes_since(email, since):
    row = _one("SELECT COUNT(*) AS total FROM email_codes WHERE email = ? AND created_at >= ?", (email, since))
    return row["total"]


def count_email_code_try(code_id):
    _run("UPDATE email_codes SET attempts = attempts + 1 WHERE id = ?", (code_id,))


def use_email_code(code_id, used_at):
    _run("UPDATE email_codes SET used_at = ? WHERE id = ?", (used_at, code_id))


def all_users():
    return _all(
        """
        SELECT id, username, email, condition, created_at, avatar_id, owned_items,
               equipped_items, game_theme, xp, level, coins, streak_current,
               streak_max, last_active_date, streak_freeze_count,
               banner_key, title_key, pinned_badges
        FROM users
        ORDER BY id
        """
    )


def set_username(user_id, username):
    _run("UPDATE users SET username = ? WHERE id = ?", (username, user_id))


def set_password(user_id, password_hash):
    _run("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))


def delete_user(user_id):
    """Remove an account and everything it saved. Used for test accounts."""
    for table in ["task_days", "tasks", "badges", "purchases", "freeze_uses",
                  "quest_claims", "day_xp", "sessions", "events", "boosts",
                  "quest_picks", "collectible_claims"]:
        _run(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
    _run("DELETE FROM users WHERE id = ?", (user_id,))


def reset_study_data(label):
    """Start the study again: save a copy of the data, then empty every table.

    label is the date and time, such as 2026-11-25-101500. Returns where the
    copy was saved. The tables stay, so the site keeps working without a
    restart. The id counters are kept on purpose: a new account never gets an
    old account's id, so a tester's old login cookie cannot open someone else's account.
    """
    if POSTGRES:
        return _reset_postgres(label)
    folder = os.path.join(os.path.dirname(config.DATABASE_PATH), "backups")
    os.makedirs(folder, exist_ok=True)
    name = f"study-before-reset-{label}.db"
    connection = get_db()
    copy = sqlite3.connect(os.path.join(folder, name))
    connection.backup(copy)
    copy.close()
    tables = [row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    # Every table is emptied, so the order of child and parent rows does not matter.
    connection.execute("PRAGMA foreign_keys = OFF")
    for table in tables:
        connection.execute(f"DELETE FROM {table}")
    connection.commit()
    connection.execute("PRAGMA foreign_keys = ON")
    return f"instance/backups/{name}"


def _reset_postgres(label):
    # The copy goes into its own schema next to the live tables. Supabase's
    # Table Editor shows it under that schema name.
    schema = "backup_" + label.replace("-", "_")
    connection = get_db()
    tables = _postgres_tables(connection)
    with connection.transaction():
        connection.execute(f"CREATE SCHEMA {schema}")
        for table in tables:
            connection.execute(f"CREATE TABLE {schema}.{table} AS TABLE public.{table}")
        # TRUNCATE without RESTART IDENTITY keeps the id counters.
        connection.execute("TRUNCATE " + ", ".join(tables))
    return f"the database schema {schema}"


def update_user(user_id, **fields):
    chosen = {key: value for key, value in fields.items() if key in USER_FIELDS}
    if not chosen:
        return
    assignments = ", ".join(f"{key} = ?" for key in chosen)
    _run(
        f"UPDATE users SET {assignments} WHERE id = ?",
        (*chosen.values(), user_id),
    )


def add_xp(user_id, amount):
    _run("UPDATE users SET xp = xp + ? WHERE id = ?", (amount, user_id))


def add_coins(user_id, amount):
    # The CASE keeps a refund from pushing the balance below zero.
    _run(
        "UPDATE users SET coins = CASE WHEN coins + ? < 0 THEN 0 ELSE coins + ? END WHERE id = ?",
        (amount, amount, user_id),
    )


def create_task(user_id, title, notes, due_date, reminder_time, repeat_rule, created_at):
    task_id = _insert(
        """
        INSERT INTO tasks
            (user_id, title, notes, due_date, reminder_time, repeat_rule, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, title, notes, due_date, reminder_time, repeat_rule, created_at),
    )
    return task_for_user(task_id, user_id)


def task_for_user(task_id, user_id):
    # user_id is required so one person cannot open another person's task.
    return _one(
        "SELECT * FROM tasks WHERE id = ? AND user_id = ?",
        (task_id, user_id),
    )


def tasks_for_user(user_id):
    return _all(
        "SELECT * FROM tasks WHERE user_id = ? ORDER BY id",
        (user_id,),
    )


def all_tasks():
    return _all("SELECT * FROM tasks ORDER BY id")


def update_task(task_id, user_id, **fields):
    chosen = {key: value for key, value in fields.items() if key in TASK_FIELDS}
    if not chosen:
        return None
    assignments = ", ".join(f"{key} = ?" for key in chosen)
    _run(
        f"UPDATE tasks SET {assignments} WHERE id = ? AND user_id = ?",
        (*chosen.values(), task_id, user_id),
    )
    return task_for_user(task_id, user_id)


def delete_task(task_id, user_id):
    _run("DELETE FROM task_days WHERE task_id = ? AND user_id = ?", (task_id, user_id))
    _run("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))


def delete_all_tasks(user_id):
    """Remove every task and return how many coins those tasks had paid."""
    rows = _all(
        "SELECT COALESCE(SUM(coins_awarded), 0) AS coins FROM task_days WHERE user_id = ?",
        (user_id,),
    )
    coins = rows[0]["coins"] if rows else 0
    _run("DELETE FROM task_days WHERE user_id = ?", (user_id,))
    _run("DELETE FROM tasks WHERE user_id = ?", (user_id,))
    return coins


def task_day(task_id, day):
    return _one(
        "SELECT * FROM task_days WHERE task_id = ? AND day = ?",
        (task_id, day),
    )


def task_day_for_user(day_id, user_id):
    return _one(
        "SELECT * FROM task_days WHERE id = ? AND user_id = ?",
        (day_id, user_id),
    )


def create_task_day(task_id, user_id, day):
    _run(
        """
        INSERT INTO task_days (task_id, user_id, day)
        VALUES (?, ?, ?)
        ON CONFLICT DO NOTHING
        """,
        (task_id, user_id, day),
    )
    return task_day(task_id, day)


def update_task_day(day_id, user_id, **fields):
    chosen = {key: value for key, value in fields.items() if key in DAY_FIELDS}
    if not chosen:
        return None
    assignments = ", ".join(f"{key} = ?" for key in chosen)
    _run(
        f"UPDATE task_days SET {assignments} WHERE id = ? AND user_id = ?",
        (*chosen.values(), day_id, user_id),
    )
    return task_day_for_user(day_id, user_id)


def delete_task_day(day_id, user_id):
    _run("DELETE FROM task_days WHERE id = ? AND user_id = ?", (day_id, user_id))


def task_days_for_user(user_id):
    return _all(
        "SELECT * FROM task_days WHERE user_id = ? ORDER BY day, id",
        (user_id,),
    )


def all_task_days():
    return _all("SELECT * FROM task_days")


def done_days(user_id):
    """Calendar days on which this person finished at least one task."""
    rows = _all(
        """
        SELECT DISTINCT day FROM task_days
        WHERE user_id = ? AND status = 'done'
        ORDER BY day
        """,
        (user_id,),
    )
    return [row["day"] for row in rows]


def completion_count(user_id):
    row = _one(
        "SELECT COUNT(*) AS total FROM task_days WHERE user_id = ? AND status = 'done'",
        (user_id,),
    )
    return row["total"] if row else 0


def add_badge(user_id, badge_key, earned_at):
    """Save a badge once. Returns False if the person already has it."""
    existing = _one(
        "SELECT id FROM badges WHERE user_id = ? AND badge_key = ?",
        (user_id, badge_key),
    )
    if existing:
        return False
    _run(
        "INSERT INTO badges (user_id, badge_key, earned_at) VALUES (?, ?, ?)",
        (user_id, badge_key, earned_at),
    )
    return True


def badges_for(user_id):
    return _all(
        "SELECT * FROM badges WHERE user_id = ? ORDER BY earned_at, id",
        (user_id,),
    )


def add_purchase(user_id, item_key, cost, created_at):
    _run(
        "INSERT INTO purchases (user_id, item_key, cost, created_at) VALUES (?, ?, ?, ?)",
        (user_id, item_key, cost, created_at),
    )


def purchases_for(user_id):
    return _all(
        "SELECT * FROM purchases WHERE user_id = ? ORDER BY created_at",
        (user_id,),
    )


def freeze_purchase_count(user_id):
    row = _one(
        """
        SELECT COUNT(*) AS total FROM purchases
        WHERE user_id = ? AND item_key = 'streak_freeze'
        """,
        (user_id,),
    )
    return row["total"] if row else 0


def freeze_days(user_id):
    rows = _all(
        "SELECT covered_day FROM freeze_uses WHERE user_id = ? ORDER BY covered_day",
        (user_id,),
    )
    return [row["covered_day"] for row in rows]


def add_freeze_day(user_id, covered_day, created_at):
    _run(
        """
        INSERT INTO freeze_uses (user_id, covered_day, created_at)
        VALUES (?, ?, ?)
        ON CONFLICT DO NOTHING
        """,
        (user_id, covered_day, created_at),
    )


def claim_quest(user_id, quest_key, day, claimed_at, coins):
    existing = _one(
        """
        SELECT id FROM quest_claims
        WHERE user_id = ? AND quest_key = ? AND day = ?
        """,
        (user_id, quest_key, day),
    )
    if existing:
        return False
    _run(
        """
        INSERT INTO quest_claims (user_id, quest_key, day, claimed_at, coins)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, quest_key, day, claimed_at, coins),
    )
    return True


def claimed_quest_keys(user_id, day):
    rows = _all(
        "SELECT quest_key FROM quest_claims WHERE user_id = ? AND day = ?",
        (user_id, day),
    )
    return {row["quest_key"] for row in rows}


def quest_coins_between(user_id, start_day, end_day):
    row = _one(
        """
        SELECT COALESCE(SUM(coins), 0) AS total FROM quest_claims
        WHERE user_id = ? AND day >= ? AND day <= ?
        """,
        (user_id, start_day, end_day),
    )
    return row["total"] if row else 0


def add_boost(user_id, kind, day, created_at):
    """Save a one-day power-up. Returns False if it is already active that day."""
    if has_boost(user_id, kind, day):
        return False
    _run(
        "INSERT INTO boosts (user_id, kind, day, created_at) VALUES (?, ?, ?, ?)",
        (user_id, kind, day, created_at),
    )
    return True


def has_boost(user_id, kind, day):
    return _one(
        "SELECT id FROM boosts WHERE user_id = ? AND kind = ? AND day = ?",
        (user_id, kind, day),
    ) is not None


def boost_days(user_id, kind):
    rows = _all("SELECT day FROM boosts WHERE user_id = ? AND kind = ?", (user_id, kind))
    return {row["day"] for row in rows}


def all_purchases():
    return _all("SELECT * FROM purchases ORDER BY id")


def all_badges():
    return _all("SELECT * FROM badges ORDER BY id")


def day_xp_map(user_id):
    """Every saved day's XP for one person, as {day: xp}."""
    rows = _all("SELECT day, xp FROM day_xp WHERE user_id = ?", (user_id,))
    return {row["day"]: row["xp"] for row in rows}


def set_day_xp(user_id, day, xp):
    _run(
        """
        INSERT INTO day_xp (user_id, day, xp) VALUES (?, ?, ?)
        ON CONFLICT (user_id, day) DO UPDATE SET xp = excluded.xp
        """,
        (user_id, day, xp),
    )


def day_xp_between(user_id, start_day, end_day):
    return _all(
        """
        SELECT day, xp FROM day_xp
        WHERE user_id = ? AND day >= ? AND day <= ?
        ORDER BY day
        """,
        (user_id, start_day, end_day),
    )


def log_event(user_id, condition, event_type, metadata, created_at):
    _run(
        """
        INSERT INTO events (user_id, condition, event_type, metadata, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, condition, event_type, json.dumps(metadata or {}), created_at),
    )


def all_events():
    return _all(
        """
        SELECT events.*, users.username
        FROM events
        JOIN users ON users.id = events.user_id
        ORDER BY events.id
        """
    )


def start_session(user_id, started_at):
    return _insert(
        """
        INSERT INTO sessions (user_id, started_at, last_seen_at)
        VALUES (?, ?, ?)
        """,
        (user_id, started_at, started_at),
    )


def session_by_id(session_id):
    return _one("SELECT * FROM sessions WHERE id = ?", (session_id,))


def touch_session(session_id, seen_at):
    _run(
        "UPDATE sessions SET last_seen_at = ? WHERE id = ? AND ended_at IS NULL",
        (seen_at, session_id),
    )


def end_session(session_id, ended_at):
    _run(
        """
        UPDATE sessions
        SET ended_at = ?, last_seen_at = ?
        WHERE id = ? AND ended_at IS NULL
        """,
        (ended_at, ended_at, session_id),
    )


def close_open_sessions(user_id, ended_at):
    # A visit that was left open ends when the page was last seen, not now.
    # Otherwise the time spent away would be counted as part of the visit.
    _run(
        """
        UPDATE sessions
        SET ended_at = COALESCE(last_seen_at, started_at, ?)
        WHERE user_id = ? AND ended_at IS NULL
        """,
        (ended_at, user_id),
    )


def all_sessions():
    return _all("SELECT * FROM sessions ORDER BY id")


def events_for_user_on(user_id, day):
    """One person's recorded actions on one calendar day."""
    return _all(
        """
        SELECT event_type, metadata, created_at FROM events
        WHERE user_id = ? AND created_at >= ? AND created_at < ?
        ORDER BY id
        """,
        (user_id, day, day + "T99"),
    )


def count_events(user_id, event_type, like=None):
    sql = "SELECT COUNT(*) AS total FROM events WHERE user_id = ? AND event_type = ?"
    params = [user_id, event_type]
    if like:
        sql += " AND metadata LIKE ?"
        params.append(like)
    row = _one(sql, params)
    return row["total"] if row else 0


def sessions_started_on(user_id, day):
    row = _one(
        "SELECT COUNT(*) AS total FROM sessions WHERE user_id = ? AND started_at >= ? AND started_at < ?",
        (user_id, day, day + "T99"),
    )
    return row["total"] if row else 0


# ---------- Daily quests ----------


def quest_picks(user_id, day):
    rows = _all("SELECT slot, quest_key FROM quest_picks WHERE user_id = ? AND day = ?", (user_id, day))
    return {row["slot"]: row["quest_key"] for row in rows}


def save_quest_pick(user_id, day, slot, quest_key):
    # DO NOTHING: two pages opening at once keep whichever pick was saved first.
    _run(
        "INSERT INTO quest_picks (user_id, day, slot, quest_key) VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING",
        (user_id, day, slot, quest_key),
    )


def quest_claim_count(user_id):
    row = _one("SELECT COUNT(*) AS total FROM quest_claims WHERE user_id = ?", (user_id,))
    return row["total"] if row else 0


def quest_sweep_days(user_id, needed):
    """Days on which this person finished every one of the daily (not event) quests."""
    rows = _all(
        """
        SELECT day FROM quest_claims
        WHERE user_id = ? AND quest_key NOT LIKE 'custom_%'
        GROUP BY day HAVING COUNT(*) >= ?
        """,
        (user_id, needed),
    )
    return [row["day"] for row in rows]


def all_quest_claims():
    return _all("SELECT * FROM quest_claims ORDER BY id")


def all_quest_picks():
    return _all("SELECT * FROM quest_picks")


def add_custom_quest(title, emoji, metric, target, reward, start_day, end_day, created_at):
    return _insert(
        """
        INSERT INTO custom_quests (title, emoji, metric, target, reward, start_day, end_day, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (title, emoji, metric, target, reward, start_day, end_day, created_at),
    )


def custom_quests_on(day):
    return _all(
        "SELECT * FROM custom_quests WHERE start_day <= ? AND end_day >= ? ORDER BY id",
        (day, day),
    )


def custom_quest(quest_id):
    return _one("SELECT * FROM custom_quests WHERE id = ?", (quest_id,))


def all_custom_quests():
    return _all("SELECT * FROM custom_quests ORDER BY start_day DESC, id DESC")


def delete_custom_quest(quest_id):
    _run("DELETE FROM custom_quests WHERE id = ?", (quest_id,))


# ---------- Limited drops ----------


def claim_collectible(item_key, user_id, supply, claimed_at):
    """Take the next copy of a limited drop. Returns its serial, or None when sold out.

    The count and the insert are one statement, so two people pressing the
    button at the same moment cannot both get the last copy.
    """
    connection = get_db()
    try:
        cursor = _execute(
            """
            INSERT INTO collectible_claims (item_key, serial, user_id, claimed_at)
            SELECT ?, COUNT(*) + 1, ?, ? FROM collectible_claims WHERE item_key = ?
            HAVING COUNT(*) < ?
            """,
            (item_key, user_id, claimed_at, item_key, supply),
        )
        connection.commit()
    except _integrity_errors():
        connection.rollback()
        return None
    if cursor.rowcount != 1:
        return None
    row = _one("SELECT serial FROM collectible_claims WHERE item_key = ? AND user_id = ?", (item_key, user_id))
    return row["serial"] if row else None


def collectible_claims():
    return _all(
        """
        SELECT collectible_claims.*, users.username
        FROM collectible_claims
        JOIN users ON users.id = collectible_claims.user_id
        ORDER BY item_key, serial
        """
    )


def claims_for(user_id):
    rows = _all("SELECT item_key, serial FROM collectible_claims WHERE user_id = ?", (user_id,))
    return {row["item_key"]: row["serial"] for row in rows}
