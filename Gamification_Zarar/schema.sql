-- FocusList database. Running the app creates any missing tables.
-- The file is safe to run more than once because of IF NOT EXISTS.

-- One row per person. condition is the study group and never changes.
-- plain = simple list. game = the same list plus points, badges, and shop.
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    -- Email, saved in lower case. Accounts from before emails
    -- were required have none. The unique index is made in database.py.
    email TEXT,
    -- Empty for accounts made with Google that never chose a password.
    password_hash TEXT NOT NULL,
    condition TEXT NOT NULL CHECK (condition IN ('plain', 'game')),
    created_at TEXT NOT NULL,
    avatar_id TEXT NOT NULL DEFAULT 'fox',
    owned_items TEXT NOT NULL DEFAULT '',
    equipped_items TEXT NOT NULL DEFAULT '',
    xp INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 1,
    coins INTEGER NOT NULL DEFAULT 0,
    streak_current INTEGER NOT NULL DEFAULT 0,
    streak_max INTEGER NOT NULL DEFAULT 0,
    last_active_date TEXT,
    streak_freeze_count INTEGER NOT NULL DEFAULT 0,
    -- No longer used. Old accounts had a recovery code; school email codes replaced it.
    recovery_hash TEXT,
    -- Plain design only: system, light, or dark.
    color_mode TEXT NOT NULL DEFAULT 'system',
    -- Game design only: the colour theme bought in the shop.
    game_theme TEXT NOT NULL DEFAULT 'galaxy',
    -- Game design only: the profile banner wallpaper, the chosen title,
    -- and up to three badge keys pinned on the banner.
    banner_key TEXT NOT NULL DEFAULT 'starlight',
    title_key TEXT NOT NULL DEFAULT '',
    pinned_badges TEXT NOT NULL DEFAULT ''
);

-- A task can be one day, or it can repeat. due_date is the first day it appears.
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    due_date TEXT NOT NULL,
    reminder_time TEXT,
    repeat_rule TEXT NOT NULL DEFAULT 'none',
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id)
);

-- One row per task per calendar day. This is where the done / not-done
-- state lives, including each repeat of a task. active_seconds and
-- timer_started_at are left from the old stopwatch and are no longer used.
CREATE TABLE IF NOT EXISTS task_days (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    day TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    active_seconds INTEGER NOT NULL DEFAULT 0,
    timer_started_at TEXT,
    completed_at TEXT,
    coins_awarded INTEGER NOT NULL DEFAULT 0,
    reminder_dismissed INTEGER NOT NULL DEFAULT 0,
    UNIQUE (task_id, day),
    FOREIGN KEY (task_id) REFERENCES tasks (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS badges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    badge_key TEXT NOT NULL,
    earned_at TEXT NOT NULL,
    UNIQUE (user_id, badge_key)
);

CREATE TABLE IF NOT EXISTS purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    item_key TEXT NOT NULL,
    cost INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

-- A covered_day is a missed day that a streak freeze saved.
CREATE TABLE IF NOT EXISTS freeze_uses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    covered_day TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (user_id, covered_day)
);

CREATE TABLE IF NOT EXISTS quest_claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    quest_key TEXT NOT NULL,
    day TEXT NOT NULL,
    claimed_at TEXT NOT NULL,
    coins INTEGER NOT NULL DEFAULT 25,
    UNIQUE (user_id, quest_key, day)
);

-- Game power-ups that last one day, such as double XP or double coins.
CREATE TABLE IF NOT EXISTS boosts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    day TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (user_id, kind, day)
);

-- XP locked in after a day has ended. Today's XP is calculated live
-- and is not stored here until that day is over.
CREATE TABLE IF NOT EXISTS day_xp (
    user_id INTEGER NOT NULL,
    day TEXT NOT NULL,
    xp INTEGER NOT NULL,
    PRIMARY KEY (user_id, day)
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    last_seen_at TEXT
);

-- Every study action we want to count later: adds, finishes, page opens, and so on.
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    condition TEXT NOT NULL,
    event_type TEXT NOT NULL,
    metadata TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tasks_user ON tasks (user_id);
CREATE INDEX IF NOT EXISTS idx_task_days_user_day ON task_days (user_id, day);
CREATE INDEX IF NOT EXISTS idx_events_condition ON events (condition, event_type);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions (user_id);

-- The daily quests picked for one person on one day. Saved the first time
-- the day is seen, so the list does not change while the person is playing.
CREATE TABLE IF NOT EXISTS quest_picks (
    user_id INTEGER NOT NULL,
    day TEXT NOT NULL,
    slot TEXT NOT NULL,
    quest_key TEXT NOT NULL,
    PRIMARY KEY (user_id, day, slot)
);

-- Event quests written by the admin. They show for every game account
-- on each day from start_day to end_day.
CREATE TABLE IF NOT EXISTS custom_quests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    emoji TEXT NOT NULL DEFAULT '⭐',
    metric TEXT NOT NULL,
    target INTEGER NOT NULL,
    reward INTEGER NOT NULL,
    start_day TEXT NOT NULL,
    end_day TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Limited drops: only "supply" copies exist on the whole site. serial is
-- the copy number (#1, #2). Each person can hold one copy of each drop.
CREATE TABLE IF NOT EXISTS collectible_claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_key TEXT NOT NULL,
    serial INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    claimed_at TEXT NOT NULL,
    UNIQUE (item_key, serial),
    UNIQUE (item_key, user_id)
);

-- 6-digit codes emailed to prove someone owns their email address.
-- purpose is signup or reset. Only a hash of the code is saved.
CREATE TABLE IF NOT EXISTS email_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    purpose TEXT NOT NULL CHECK (purpose IN ('signup', 'reset')),
    code_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    used_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_email_codes ON email_codes (email, purpose);
CREATE INDEX IF NOT EXISTS idx_events_user ON events (user_id, created_at);
