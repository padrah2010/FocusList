"""Rules shared by both designs, plus the rewards used only by the game design.

Streaks are saved for everyone, because consistency is one of the study
measures. Points, coins, badges, and quests are calculated only for people
in the game group. The plain pages never show those rewards.
"""

import random
from datetime import date, datetime, timedelta

import config
import cosmetics
import database
import quests

# The game character is drawn in templates/_avatar.html. Its body colour
# is the "skin". Some skins unlock at a higher level.
SKINS = [
    {"id": "red", "name": "Red", "body": "#e5484d", "shade": "#a92f33", "level": 1},
    {"id": "blue", "name": "Blue", "body": "#3e7bfa", "shade": "#2a54b5", "level": 1},
    {"id": "green", "name": "Green", "body": "#30a46c", "shade": "#1f7049", "level": 1},
    {"id": "yellow", "name": "Yellow", "body": "#f5c84c", "shade": "#c49522", "level": 1},
    {"id": "pink", "name": "Pink", "body": "#f17ab8", "shade": "#b9518a", "level": 1},
    {"id": "purple", "name": "Purple", "body": "#8e4ec6", "shade": "#61318f", "level": 1},
    {"id": "orange", "name": "Orange", "body": "#f76b15", "shade": "#b54a0a", "level": 2},
    {"id": "cyan", "name": "Cyan", "body": "#12b5cb", "shade": "#0b7d8c", "level": 3},
    {"id": "white", "name": "Snow", "body": "#eceef3", "shade": "#b8bcc8", "level": 5},
    {"id": "black", "name": "Shadow", "body": "#3a3f4b", "shade": "#20232b", "level": 7},
    {"id": "gold", "name": "Gold", "body": "url(#g-gold)", "shade": "#a8781a", "level": 10},
    {"id": "galaxy", "name": "Galaxy", "body": "url(#g-galaxy)", "shade": "#2a1660", "level": 12},
    # Limited drops (cosmetics.DROP_SKINS): only the numbered owners can wear these.
    {"id": "ruby", "name": "Ruby", "body": "url(#g-ruby)", "shade": "#7a0b24", "level": 1, "drop": True},
    {"id": "holo", "name": "Holo", "body": "url(#g-holo)", "shade": "#4b3a8f", "level": 1, "drop": True},
]

# Accounts made before the drawn character picked an animal. Each maps to a skin.
OLD_AVATARS = {"fox": "red", "panda": "white", "owl": "purple", "cat": "yellow", "robot": "blue",
               "frog": "green", "tiger": "orange", "unicorn": "pink", "alien": "green", "dragon": "purple"}

# Rarer gear gives a bigger perk. weight is the chance out of 100 in a mystery box.
RARITIES = {
    "common": {"name": "Common", "weight": 55},
    "rare": {"name": "Rare", "weight": 30},
    "epic": {"name": "Epic", "weight": 12},
    "legendary": {"name": "Legendary", "weight": 3},
}

# The character wears one item in each slot. Each slot is drawn in its own
# place: hats on the head, face items over the eyes, back items behind it.
SLOTS = {"hat": "Hat", "face": "Face", "outfit": "Outfit", "back": "Back", "hand": "Held item", "pet": "Pet", "aura": "Aura"}


def _gear(key, name, emoji, slot, rarity, cost, level=1, task=0, quest=0):
    return {"key": key, "name": name, "emoji": emoji, "slot": slot, "rarity": rarity,
            "cost": cost, "level": level, "task": task, "quest": quest}


# task = extra coins for each finished task. quest = extra coins for each quest.
# cost None means the item only comes out of a mystery box.
ACCESSORIES = [
    _gear("cap", "Cap", "🧢", "hat", "common", 20, task=1),
    _gear("beanie", "Beanie", "🧶", "hat", "common", 25, quest=5),
    _gear("headphones", "Headphones", "🎧", "hat", "rare", 50, 2, task=2),
    _gear("grad_cap", "Grad cap", "🎓", "hat", "rare", 45, 2, quest=10),
    _gear("viking", "Viking helmet", "⛑️", "hat", "epic", 95, 4, task=3),
    _gear("top_hat", "Top hat", "🎩", "hat", "epic", 90, 4, quest=15),
    _gear("crown", "Crown", "👑", "hat", "legendary", None, task=5),
    _gear("halo", "Halo", "😇", "hat", "legendary", None, quest=25),
    _gear("glasses", "Glasses", "👓", "face", "common", 30, task=1),
    _gear("star_eyes", "Star eyes", "🤩", "face", "rare", 55, 2, quest=10),
    _gear("shades", "Shades", "🕶️", "face", "rare", 55, 2, task=2),
    _gear("heart_eyes", "Heart eyes", "😍", "face", "epic", 95, 4, quest=15),
    _gear("goggles", "Goggles", "🥽", "face", "epic", 95, 4, task=3),
    _gear("cyber", "Cyber visor", "🤖", "face", "legendary", None, task=5, quest=10),
    _gear("bowtie", "Bow tie", "🎀", "outfit", "common", 20, task=1),
    _gear("scarf", "Scarf", "🧣", "outfit", "common", 25, quest=5),
    _gear("hoodie", "Hoodie", "🧥", "outfit", "rare", 60, 3, task=2),
    _gear("tuxedo", "Tuxedo", "🤵", "outfit", "epic", 110, 5, task=3),
    _gear("gold_chain", "Gold chain", "📿", "outfit", "legendary", None, quest=25),
    _gear("backpack", "Backpack", "🎒", "back", "common", 30, quest=5),
    _gear("cape", "Hero cape", "🦸", "back", "rare", 65, 3, task=2),
    _gear("jetpack", "Jetpack", "🚀", "back", "epic", 120, 6, task=3),
    _gear("wings", "Angel wings", "👼", "back", "legendary", None, task=5, quest=10),
    _gear("pencil", "Pencil", "✏️", "hand", "common", 25, quest=5),
    _gear("wand", "Magic wand", "🪄", "hand", "rare", 60, 3, quest=10),
    _gear("trophy", "Trophy", "🏆", "hand", "epic", 100, 5, quest=15),
    _gear("star", "Laser sword", "⚔️", "hand", "legendary", None, task=5),
    _gear("slime", "Slime pet", "🟢", "pet", "common", 40, quest=5),
    _gear("drone", "Robo drone", "🛸", "pet", "rare", 75, 3, task=2),
    _gear("ghost", "Ghost pet", "👻", "pet", "epic", 130, 6, quest=15),
    _gear("dragon_pet", "Baby dragon", "🐉", "pet", "legendary", None, task=5, quest=10),
    _gear("glow", "Glow", "✨", "aura", "common", 35, task=1),
    _gear("aura_ice", "Frost aura", "❄️", "aura", "rare", 70, 3, task=2),
    _gear("aura_fire", "Fire aura", "🔥", "aura", "epic", 120, 6, task=3),
    _gear("aura_rainbow", "Rainbow aura", "🌈", "aura", "legendary", None, task=5, quest=10),
]

# Power-ups are used up. A freeze waits in the pocket. A boost lasts for today only.
POWERUPS = [
    {"key": "streak_freeze", "name": "Streak freeze", "emoji": "🧊", "cost": 50,
     "detail": "Saves one missed day. If you miss more days than you have freezes, the streak starts over and the freeze stays in your pocket."},
    {"key": "double_xp", "name": "Double XP", "emoji": "⚡", "cost": 60,
     "detail": "Today's XP counts twice towards your level. Lasts until midnight."},
    {"key": "coin_rush", "name": "Coin rush", "emoji": "💰", "cost": 40,
     "detail": "Every task you finish today pays double coins. Lasts until midnight."},
]

# Colour themes change the whole game screen. Galaxy is free.
THEMES = [
    {"key": "galaxy", "name": "Galaxy", "emoji": "🌌", "cost": 0, "level": 1},
    {"key": "sunset", "name": "Sunset", "emoji": "🌅", "cost": 80, "level": 1},
    {"key": "ocean", "name": "Ocean", "emoji": "🌊", "cost": 80, "level": 1},
    {"key": "forest", "name": "Forest", "emoji": "🌲", "cost": 80, "level": 2},
    {"key": "neon", "name": "Neon arcade", "emoji": "🕹️", "cost": 150, "level": 4},
]

BOX = {"key": "mystery_box", "name": "Mystery box", "emoji": "🎁", "cost": 75}
# Coins handed back when the box gives something you already own.
BOX_REFUND = 35

def _badge(key, name, emoji, detail, group, tier, stat=None, target=None, soon=False):
    """stat and target turn a count badge into a progress bar, such as 37 / 50 tasks.
    soon marks a badge for a feature that is not live yet: it shows, but nobody can earn it."""
    return {"key": key, "name": name, "emoji": emoji, "detail": detail, "group": group,
            "tier": tier, "stat": stat, "target": target, "soon": soon}


# tier sets the frame colour: bronze, silver, gold, diamond, or legend.
BADGES = [
    _badge("first_task", "First task", "🎯", "Finish a task for the first time.", "Getting started", "bronze", "finished", 1),
    _badge("level_up", "Level up", "🚀", "Reach level 2.", "Getting started", "bronze", "level", 2),
    _badge("first_quest", "Quest taker", "📜", "Finish a daily quest.", "Getting started", "bronze", "quests", 1),
    _badge("planner", "Planner", "🗓️", "Add a task for a future day.", "Getting started", "bronze"),
    _badge("habit_maker", "Habit maker", "🔁", "Create a repeating task.", "Getting started", "bronze"),
    _badge("reminder_set", "Heads-up", "⏰", "Give a task a reminder.", "Getting started", "bronze"),
    _badge("dressed_up", "Dressed up", "🧢", "Wear your first piece of gear.", "Getting started", "bronze"),
    _badge("show_off", "Show-off", "🖼️", "Change your profile banner, title, or pinned badges.", "Getting started", "bronze"),

    _badge("streak_3", "Warming up", "🕯️", "Reach a 3-day streak.", "Streaks", "bronze", "streak", 3),
    _badge("streak_7", "One week", "🔥", "Reach a 7-day streak.", "Streaks", "silver", "streak", 7),
    _badge("streak_14", "Fortnight", "☄️", "Reach a 14-day streak.", "Streaks", "silver", "streak", 14),
    _badge("streak_30", "One month", "🏆", "Reach a 30-day streak.", "Streaks", "gold", "streak", 30),
    _badge("streak_60", "Two months", "🌋", "Reach a 60-day streak.", "Streaks", "gold", "streak", 60),
    _badge("streak_100", "Century", "💯", "Reach a 100-day streak.", "Streaks", "diamond", "streak", 100),
    _badge("streak_365", "Year of focus", "👑", "Reach a 365-day streak.", "Streaks", "diamond", "streak", 365),
    _badge("freeze_saved", "Saved by ice", "🧊", "Have a streak freeze save a missed day.", "Streaks", "silver"),
    _badge("comeback", "Comeback", "🌱", "Finish a task after a break of 3 days or more.", "Streaks", "bronze"),

    _badge("tasks_10", "10 tasks", "✅", "Finish 10 tasks in total.", "Tasks finished", "bronze", "finished", 10),
    _badge("tasks_25", "25 tasks", "📦", "Finish 25 tasks in total.", "Tasks finished", "bronze", "finished", 25),
    _badge("tasks_50", "50 tasks", "💎", "Finish 50 tasks in total.", "Tasks finished", "silver", "finished", 50),
    _badge("tasks_100", "100 tasks", "🎖️", "Finish 100 tasks in total.", "Tasks finished", "silver", "finished", 100),
    _badge("tasks_250", "250 tasks", "🏵️", "Finish 250 tasks in total.", "Tasks finished", "gold", "finished", 250),
    _badge("tasks_500", "500 tasks", "🥇", "Finish 500 tasks in total.", "Tasks finished", "gold", "finished", 500),
    _badge("tasks_1000", "1,000 tasks", "🌠", "Finish 1,000 tasks in total.", "Tasks finished", "diamond", "finished", 1000),

    _badge("day_cleared", "Full day", "🌟", "Finish every task due on a day.", "Perfect days", "bronze", "perfect", 1),
    _badge("perfect_5", "High five", "🖐️", "Have 5 days with every task finished.", "Perfect days", "silver", "perfect", 5),
    _badge("perfect_25", "Flawless", "💠", "Have 25 days with every task finished.", "Perfect days", "gold", "perfect", 25),
    _badge("perfect_week", "Perfect week", "🌈", "Finish every task 7 days in a row.", "Perfect days", "diamond", "perfect_run", 7),

    _badge("early_bird", "Early bird", "🌅", "Finish a task before 8 AM.", "Habits", "silver"),
    _badge("night_owl", "Night owl", "🦉", "Finish a task after 10 PM.", "Habits", "silver"),
    _badge("weekend_warrior", "Weekend warrior", "🏖️", "Finish tasks on both days of a weekend.", "Habits", "silver"),
    _badge("speed_run", "Speed run", "⚡", "Finish 5 tasks inside one hour.", "Habits", "gold"),
    _badge("big_day", "Big day", "🏋️", "Finish 10 tasks in one day.", "Habits", "gold"),

    _badge("level_5", "Level 5", "⭐", "Reach level 5.", "Levels", "silver", "level", 5),
    _badge("level_10", "Level 10", "🌟", "Reach level 10.", "Levels", "gold", "level", 10),
    _badge("level_20", "Level 20", "💫", "Reach level 20.", "Levels", "diamond", "level", 20),

    _badge("quests_10", "Adventurer", "🗺️", "Finish 10 daily quests.", "Quests", "bronze", "quests", 10),
    _badge("quests_50", "Quest hunter", "🏹", "Finish 50 daily quests.", "Quests", "gold", "quests", 50),
    _badge("quests_100", "Quest master", "🐉", "Finish 100 daily quests.", "Quests", "diamond", "quests", 100),
    _badge("quest_sweep", "Clean sweep", "🧹", "Finish all three daily quests in one day.", "Quests", "silver"),

    _badge("collector_5", "Collector", "🎒", "Own 5 pieces of gear.", "Collection", "bronze", "gear", 5),
    _badge("collector_15", "Hoarder", "🗃️", "Own 15 pieces of gear.", "Collection", "gold", "gear", 15),
    _badge("lucky", "Lucky", "🍀", "Win a legendary from a crate.", "Collection", "gold"),
    _badge("big_spender", "Big spender", "💸", "Spend 1,000 coins in total.", "Collection", "gold", "spent", 1000),
    _badge("card_holder", "Card holder", "🃏", "Claim a numbered copy of a limited drop.", "Collection", "diamond"),

    # One copy on the whole site, for whoever reaches Legend League first once trophies go live.
    _badge("first_legend", "First Legend", "👑", "Be the first player on the site to reach Legend League. Only one person can ever earn it.",
           "Trophies", "legend", soon=True),
]

BADGE_GROUPS = []
for _entry in BADGES:
    if _entry["group"] not in BADGE_GROUPS:
        BADGE_GROUPS.append(_entry["group"])

MAX_PINS = 3

COINS_PER_TASK = 10


def item_list(text):
    return [part for part in (text or "").split(",") if part]


def join_items(items):
    return ",".join(sorted(set(items)))


def as_date(value):
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def skin_by_id(skin_id):
    skin_id = OLD_AVATARS.get(skin_id, skin_id)
    for skin in SKINS:
        if skin["id"] == skin_id:
            return skin
    return SKINS[0]


def _find(items, key):
    for item in items:
        if item["key"] == key:
            return item
    return None


def accessory(key):
    return _find(ACCESSORIES, key)


def shop_item(key):
    """Any item in the shop, with its kind: accessory, power, theme, or box."""
    if key == BOX["key"]:
        return dict(BOX, kind="box")
    for kind, items in (("accessory", ACCESSORIES), ("power", POWERUPS), ("theme", THEMES)):
        item = _find(items, key)
        if item:
            return dict(item, kind=kind)
    return None


def perk_text(item):
    parts = []
    if item.get("task"):
        parts.append(f"+{item['task']} 🪙 per task")
    if item.get("quest"):
        parts.append(f"+{item['quest']} 🪙 per quest")
    return " · ".join(parts)


def worn(user):
    """The accessory in each slot, at most one per slot."""
    chosen = {}
    for key in item_list(user["equipped_items"]):
        item = accessory(key)
        if item and item["slot"] not in chosen:
            chosen[item["slot"]] = item
    return chosen


def look_for(user):
    """Everything needed to draw the avatar wearing its gear."""
    gear = worn(user)
    skin = skin_by_id(user["avatar_id"])
    look = {"body": skin["body"], "shade": skin["shade"]}
    for slot in SLOTS:
        look[slot] = gear[slot]["key"] if slot in gear else ""
    return look


def try_on(look, slot, key):
    """The same look with one slot changed, for previews in the shop and locker.

    The aura ring is left off unless the aura itself is being shown, so a
    grid of small previews is not a wall of glowing rings.
    """
    preview = dict(look, **{slot: key})
    if slot != "aura":
        preview["aura"] = ""
    return preview


def gear_bonus(user):
    gear = worn(user).values()
    return {
        "task": sum(item["task"] for item in gear),
        "quest": sum(item["quest"] for item in gear),
    }


def boost_active(user, kind, day=None):
    return database.has_boost(user["id"], kind, (day or config.today()).isoformat())


def task_coins(user):
    """Coins for one finished task: the base, plus gear, doubled by a coin rush."""
    coins = COINS_PER_TASK + gear_bonus(user)["task"]
    if boost_active(user, "coin_rush"):
        coins *= 2
    return coins


def occurs_on(task, day):
    """True when this task should appear on that calendar day.

    "none" shows the task only on its due date.
    "daily" shows it on the due date and every day after that.
    "weekdays" shows it on the due date and every Monday to Friday after that.
    "weekly" shows it on the due date and every 7 days after that.
    "monthly" shows it on the same date each month. A month without
    that date (such as 31 February) is skipped.
    """
    due = as_date(task["due_date"])
    day = as_date(day)
    rule = task["repeat_rule"]
    if rule == "none":
        return day == due
    if day < due:
        return False
    if rule == "daily":
        return True
    if rule == "weekdays":
        return day == due or day.weekday() < 5
    if rule == "weekly":
        return (day - due).days % 7 == 0
    if rule == "monthly":
        return day.day == due.day
    return False


def xp_for_ratio(done, total):
    """Turn today's finished / due tasks into XP.

    The game design awards the day's XP from that ratio, not a flat
    amount per task. Two finished out of four is 50 XP. The whole list
    is 100 XP. Checking or unchecking a task changes the number straight away.
    """
    if total <= 0:
        return 0
    return int((100 * done) / total + 0.5)


def level_progress(total_xp):
    """Work out the level bar from lifetime XP.

    Level 1 needs 100 XP to reach level 2. Level 2 needs 200 more.
    Level 3 needs 300 more. The cost is always 100 times the current level.
    """
    level = 1
    remaining = max(0, int(total_xp))
    while True:
        need = 100 * level
        if remaining < need:
            percent = int((100 * remaining) / need) if need else 0
            return {
                "level": level,
                "into": remaining,
                "need": need,
                "percent": percent,
                "title": title_for_level(level),
            }
        remaining -= need
        level += 1


def title_for_level(level):
    # The title changes at levels 3, 5, 8, and 12. Level 2 is still Starter.
    if level >= 12:
        return "Legend"
    if level >= 8:
        return "Champion"
    if level >= 5:
        return "Achiever"
    if level >= 3:
        return "Organiser"
    return "Starter"


def stars_for_percent(percent):
    """1 to 5 stars for a past day. Zero finished tasks is zero stars."""
    if percent <= 0:
        return 0
    if percent <= 20:
        return 1
    if percent <= 40:
        return 2
    if percent <= 60:
        return 3
    if percent <= 80:
        return 4
    return 5


def _dates(values):
    return [as_date(value) for value in values]


def plan_freeze_days(success_days, today, already_covered, freezes_left):
    """Decide which recent missed days a freeze should save.

    Freezes only fill the hole between the latest finished streak and today.
    They do not rewrite older gaps. If the hole is bigger than the number
    of freezes in the pocket, nothing is spent.
    """
    success = {day for day in _dates(success_days) if day <= today}
    covered = {day for day in _dates(already_covered) if day < today}
    if not success or freezes_left <= 0:
        return []

    misses = []
    day = today - timedelta(days=1)
    first = min(success)
    while True:
        if day in success or day in covered:
            break
        misses.append(day)
        day -= timedelta(days=1)
        if day < first:
            return []
        if len(misses) > freezes_left:
            return []
    if not misses:
        return []
    if not any(item <= day for item in success):
        return []
    return misses


def streak_numbers(success_days, today, covered_days):
    """Current streak and best streak.

    A successful day has at least one finished task. A covered day is a
    miss saved by a freeze: the chain continues, but that day does not
    add a point. Today does not wipe the streak if it is not finished yet.
    """
    success = {day for day in _dates(success_days) if day <= today}
    covered = {day for day in _dates(covered_days) if day < today}
    if not success:
        return 0, 0

    streak = 0
    best = 0
    day = min(success)
    while day <= today:
        if day in success:
            streak += 1
            if streak > best:
                best = streak
        elif day == today:
            break
        elif day in covered and streak > 0:
            pass
        else:
            streak = 0
        day += timedelta(days=1)
    return streak, best


def tasks_on(tasks, day):
    return [task for task in tasks if occurs_on(task, day)]


def day_counts(tasks, day_rows, day):
    """How many tasks are due on a day, and how many of those are finished."""
    due = tasks_on(tasks, day)
    done_keys = {
        (row["task_id"], row["day"])
        for row in day_rows
        if row["status"] == "done"
    }
    done = sum(1 for task in due if (task["id"], day.isoformat()) in done_keys)
    return done, len(due)


def week_strip(tasks, day_rows, day, today):
    """Monday to Sunday around the chosen day, with done / due counts for each."""
    start = day - timedelta(days=day.weekday())
    week = []
    for offset in range(7):
        current = start + timedelta(days=offset)
        done, total = day_counts(tasks, day_rows, current)
        week.append(
            {
                "date": current,
                "iso": current.isoformat(),
                "done": done,
                "total": total,
                "is_today": current == today,
                "is_selected": current == day,
            }
        )
    return week


def missed_tasks(tasks, day_rows, today, look_back=14):
    """One-day tasks from the last two weeks that were never finished.

    Without this list, a task left over from yesterday would disappear
    from view. Repeating tasks are left out because they come back anyway.
    """
    done_keys = {
        (row["task_id"], row["day"]) for row in day_rows if row["status"] == "done"
    }
    oldest = today - timedelta(days=look_back)
    missed = []
    for task in tasks:
        if task["repeat_rule"] != "none":
            continue
        due = as_date(task["due_date"])
        if oldest <= due < today and (task["id"], task["due_date"]) not in done_keys:
            missed.append({"task": task, "due": due, "days_ago": (today - due).days})
    missed.sort(key=lambda item: item["due"], reverse=True)
    return missed


def materialize_day(user_id, day):
    """Make sure each task due on this day has a done / not-done row, then return them."""
    day = as_date(day)
    rows = []
    for task in database.tasks_for_user(user_id):
        if not occurs_on(task, day):
            continue
        day_row = database.task_day(task["id"], day.isoformat())
        if day_row is None:
            day_row = database.create_task_day(task["id"], user_id, day.isoformat())
        rows.append({"task": task, "day": day_row})
    rows.sort(key=lambda item: (item["day"]["status"] == "done", item["task"]["id"]))
    return rows


def refresh_streak(user):
    """Recalculate the saved streak from finished tasks and freezes."""
    today = config.today()
    success = database.done_days(user["id"])
    covered = database.freeze_days(user["id"])
    owned = database.freeze_purchase_count(user["id"])
    unused = max(0, owned - len(covered))
    new_days = plan_freeze_days(success, today, covered, unused)
    for covered_day in new_days:
        database.add_freeze_day(user["id"], covered_day.isoformat(), config.stamp())
        covered.append(covered_day.isoformat())
    current, best = streak_numbers(success, today, covered)
    last_active = None
    past_success = [day for day in _dates(success) if day <= today]
    if past_success:
        last_active = max(past_success).isoformat()
    database.update_user(
        user["id"],
        streak_current=current,
        streak_max=best,
        last_active_date=last_active,
        streak_freeze_count=max(0, owned - len(set(covered))),
    )
    return {"current": current, "best": best, "new_freezes": new_days}


def close_past_days(user):
    """Bring the saved XP for days that are already over up to date.

    Today's score stays live, so it is not saved here. A past day is
    re-scored on every visit, so ticking (or unticking) a task on an
    earlier day still changes that day's XP. Before, a day was saved once,
    the first time it was seen: a list ticked off later stayed at 0 XP.
    Returns the change in lifetime XP.
    """
    if user["condition"] != "game":
        return 0
    tasks = database.tasks_for_user(user["id"])
    saved = database.day_xp_map(user["id"])
    today = config.today()
    yesterday = today - timedelta(days=1)
    doubled = database.boost_days(user["id"], "double_xp")
    day_rows = database.task_days_for_user(user["id"])
    done_keys = {(row["task_id"], row["day"]) for row in day_rows if row["status"] == "done"}
    scores = {}
    if tasks:
        start = max(min(as_date(task["due_date"]) for task in tasks), today - timedelta(days=400))
        for day in _each_day(start, yesterday):
            iso = day.isoformat()
            due = [task for task in tasks if occurs_on(task, day)]
            if due:
                done = sum(1 for task in due if (task["id"], iso) in done_keys)
                scores[iso] = xp_for_ratio(done, len(due)) * (2 if iso in doubled else 1)
    change = 0
    for iso in set(scores) | {day for day in saved if day < today.isoformat()}:
        xp = scores.get(iso, 0)
        if saved.get(iso) != xp:
            database.set_day_xp(user["id"], iso, xp)
            change += xp - int(saved.get(iso) or 0)
    if change:
        database.add_xp(user["id"], change)
    return change


def _quest_states(user, day, tasks, day_rows, create=True):
    """Today's quests (see quests.py) with progress, claimed flags, and the coin reward.

    Gear that pays "per quest" adds its bonus on top of each quest's own reward.
    """
    today_xp = live_xp(user, tasks, day_rows)
    metrics = quests.day_metrics(user, day, tasks, day_rows, today_xp, int(user["streak_current"] or 0))
    claimed = database.claimed_quest_keys(user["id"], day.isoformat())
    bonus = gear_bonus(user)["quest"]
    states = quests.todays_quests(user, day, metrics, create)
    for state in states:
        state["claimed"] = state["key"] in claimed
        state["reward"] += bonus
    return states


def award_quests(user, day, tasks, day_rows, visiting=True):
    if user["condition"] != "game":
        return []
    awarded = []
    for state in _quest_states(user, day, tasks, day_rows, create=visiting):
        if not state["done"] or state["claimed"]:
            continue
        coins = state["reward"]
        saved = database.claim_quest(
            user["id"], state["key"], day.isoformat(), config.stamp(), coins
        )
        if not saved:
            continue
        database.add_coins(user["id"], coins)
        database.log_event(
            user["id"],
            user["condition"],
            "quest_completed",
            {"quest": state["key"], "coins": coins},
            config.stamp(),
        )
        awarded.append({"key": state["key"], "name": state["name"], "coins": coins})
    return awarded


def badge_info(key):
    return _find(BADGES, key)


class BadgeStats:
    """Numbers the badges are checked against, each worked out only when first asked for.

    Most badges are already earned on most visits, so the slow ones (such as
    walking every day for perfect days) usually never run.
    """

    def __init__(self, user, tasks, day_rows):
        self.user = user
        self.tasks = tasks
        self.day_rows = day_rows
        self._cache = {}

    def __getitem__(self, name):
        if name not in self._cache:
            self._cache[name] = getattr(self, "_" + name)()
        return self._cache[name]

    def _done_rows(self):
        return [row for row in self.day_rows if row["status"] == "done"]

    def _finished(self):
        return len(self["done_rows"])

    def _streak(self):
        return max(int(self.user["streak_current"] or 0), int(self.user["streak_max"] or 0))

    def _level(self):
        return int(self.user["level"] or 1)

    def _quests(self):
        return database.quest_claim_count(self.user["id"])

    def _gear(self):
        return sum(1 for key in item_list(self.user["owned_items"]) if accessory(key))

    def _spent(self):
        return sum(int(row["cost"]) for row in database.purchases_for(self.user["id"]))

    def _perfect_days(self):
        """Every day so far on which each task due was finished."""
        if not self.tasks:
            return []
        today = config.today()
        start = max(min(as_date(task["due_date"]) for task in self.tasks), today - timedelta(days=400))
        done_keys = {(row["task_id"], row["day"]) for row in self["done_rows"]}
        perfect = []
        for day in _each_day(start, today):
            due = [task for task in self.tasks if occurs_on(task, day)]
            if due and all((task["id"], day.isoformat()) in done_keys for task in due):
                perfect.append(day)
        return perfect

    def _perfect(self):
        return len(self["perfect_days"])

    def _perfect_run(self):
        best = run = 0
        previous = None
        for day in self["perfect_days"]:
            run = run + 1 if previous and day - previous == timedelta(days=1) else 1
            best = max(best, run)
            previous = day
        return best

    def _tick_times(self):
        return sorted(datetime.fromisoformat(row["completed_at"]) for row in self["done_rows"] if row["completed_at"])

    def _speed_run(self):
        times = self["tick_times"]
        start = 0
        for end in range(len(times)):
            while times[end] - times[start] > timedelta(hours=1):
                start += 1
            if end - start + 1 >= 5:
                return True
        return False

    def _big_day(self):
        per_day = {}
        for moment in self["tick_times"]:
            per_day[moment.date()] = per_day.get(moment.date(), 0) + 1
        return any(count >= 10 for count in per_day.values())

    def _weekend(self):
        days = {as_date(row["day"]) for row in self["done_rows"]}
        return any(day.weekday() == 5 and day + timedelta(days=1) in days for day in days)

    def _comeback(self):
        days = sorted({as_date(row["day"]) for row in self["done_rows"]})
        return any((later - earlier).days >= 4 for earlier, later in zip(days, days[1:]))


def _badge_checks(user, stats):
    """One test per badge key. Count badges compare a stat to their target."""
    checks = {
        badge["key"]: (lambda badge=badge: stats[badge["stat"]] >= badge["target"])
        for badge in BADGES if badge["stat"]
    }
    tasks = stats.tasks
    checks.update({
        "planner": lambda: any(task["due_date"] > str(task["created_at"])[:10] for task in tasks),
        "habit_maker": lambda: any(task["repeat_rule"] != "none" for task in tasks),
        "reminder_set": lambda: any(task["reminder_time"] for task in tasks),
        "dressed_up": lambda: bool(item_list(user["equipped_items"])),
        "show_off": lambda: database.count_events(user["id"], "banner_changed") > 0,
        "freeze_saved": lambda: bool(database.freeze_days(user["id"])),
        "comeback": lambda: stats["comeback"],
        "early_bird": lambda: any(moment.hour < 8 for moment in stats["tick_times"]),
        "night_owl": lambda: any(moment.hour >= 22 for moment in stats["tick_times"]),
        "weekend_warrior": lambda: stats["weekend"],
        "speed_run": lambda: stats["speed_run"],
        "big_day": lambda: stats["big_day"],
        "quest_sweep": lambda: bool(database.quest_sweep_days(user["id"], len(quests.SLOTS))),
        "lucky": lambda: database.count_events(user["id"], "box_opened", '%"rarity": "legendary"%') > 0,
        "card_holder": lambda: bool(database.claims_for(user["id"])),
        # Trophies are not live yet, so nobody can reach Legend League.
        "first_legend": lambda: False,
    })
    return checks


def award_badges(user, tasks, day_rows):
    if user["condition"] != "game":
        return []
    earned_keys = {row["badge_key"] for row in database.badges_for(user["id"])}
    if len(earned_keys) >= len(BADGES) - sum(1 for badge in BADGES if badge["soon"]):
        return []
    checks = _badge_checks(user, BadgeStats(user, tasks, day_rows))
    awarded = []
    for badge in BADGES:
        if badge["key"] in earned_keys or badge["soon"]:
            continue
        if not checks[badge["key"]]():
            continue
        if database.add_badge(user["id"], badge["key"], config.stamp()):
            database.log_event(
                user["id"],
                user["condition"],
                "badge_earned",
                {"badge": badge["key"]},
                config.stamp(),
            )
            awarded.append(badge)
    return awarded


def live_xp(user, tasks, day_rows):
    """Today's XP, which is not locked in yet. A Double XP boost doubles it."""
    done, total = day_counts(tasks, day_rows, config.today())
    xp = xp_for_ratio(done, total)
    return xp * 2 if boost_active(user, "double_xp") else xp


def sync_progress(user_id, visiting=True):
    """Bring streaks, XP, badges, and quests up to date.

    Called when a page opens and again after a task changes. Running it
    twice does not pay a reward twice.
    """
    user = database.user_by_id(user_id)
    if user is None:
        return _empty_summary()
    # Compare with the saved streak so we only record a real increase.
    previous_streak = int(user["streak_current"] or 0)
    streak = refresh_streak(user)
    user = database.user_by_id(user_id)
    if streak["current"] > previous_streak:
        database.log_event(
            user_id,
            user["condition"],
            "streak_continued",
            {"streak": streak["current"]},
            config.stamp(),
        )
    if user["condition"] != "game":
        return _empty_summary()

    close_past_days(user)
    user = database.user_by_id(user_id)
    today = config.today()
    tasks = database.tasks_for_user(user_id)
    day_rows = database.task_days_for_user(user_id)
    total_xp = int(user["xp"]) + live_xp(user, tasks, day_rows)
    progress = level_progress(total_xp)
    level_up = progress["level"] > int(user["level"])
    if progress["level"] != int(user["level"]):
        database.update_user(user_id, level=progress["level"])
        user = database.user_by_id(user_id)
    if level_up:
        database.log_event(
            user_id,
            user["condition"],
            "level_up",
            {"level": progress["level"], "title": progress["title"]},
            config.stamp(),
        )
    badges = award_badges(user, tasks, day_rows)
    claimed = award_quests(user, today, tasks, day_rows, visiting)
    return {
        "badges": badges,
        "quests": claimed,
        "level_up": level_up,
        "level": progress["level"],
        "title": progress["title"],
    }


def _empty_summary():
    return {
        "badges": [],
        "quests": [],
        "level_up": False,
        "level": 1,
        "title": "Starter",
    }


def hud(user):
    """The small status panel on the game design: level, coins, streak, quests."""
    today = config.today()
    tasks = database.tasks_for_user(user["id"])
    day_rows = database.task_days_for_user(user["id"])
    done, total = day_counts(tasks, day_rows, today)
    today_xp = live_xp(user, tasks, day_rows)
    progress = level_progress(int(user["xp"]) + today_xp)
    quest_list = _quest_states(user, today, tasks, day_rows)
    bonus = gear_bonus(user)
    return {
        "level": progress["level"],
        "title": progress["title"],
        "into": progress["into"],
        "need": progress["need"],
        "percent": progress["percent"],
        "total_xp": int(user["xp"]) + today_xp,
        "today_xp": today_xp,
        "today_done": done,
        "today_total": total,
        "coins": user["coins"],
        "streak": user["streak_current"],
        "best_streak": user["streak_max"],
        "freezes": user["streak_freeze_count"],
        "quests": quest_list,
        "look": look_for(user),
        "theme": user["game_theme"] or "galaxy",
        "task_coins": task_coins(user),
        "quest_bonus": bonus["quest"],
        "quest_rewards": [quests.DIFFICULTY[slot]["reward"] + bonus["quest"] for slot in quests.SLOTS],
        "bonus": bonus,
        "double_xp": boost_active(user, "double_xp"),
        "coin_rush": boost_active(user, "coin_rush"),
    }


def profile_stats(user):
    """Numbers for the profile page, including repeating-task percentages."""
    panel = hud(user)
    day_rows = database.task_days_for_user(user["id"])
    today = config.today()
    done_keys = {
        (row["task_id"], row["day"]) for row in day_rows if row["status"] == "done"
    }
    repeating = []
    for task in database.tasks_for_user(user["id"]):
        if task["repeat_rule"] == "none":
            continue
        start = as_date(task["due_date"])
        if start > today:
            continue
        due_days = 0
        done_days = 0
        day = start
        while day <= today:
            if occurs_on(task, day):
                due_days += 1
                if (task["id"], day.isoformat()) in done_keys:
                    done_days += 1
            day += timedelta(days=1)
        percent = int((100 * done_days) / due_days) if due_days else 0
        repeating.append(
            {
                "title": task["title"],
                "rule": task["repeat_rule"],
                "done": done_days,
                "due": due_days,
                "percent": percent,
            }
        )
    badge_cards = badge_board(user, database.tasks_for_user(user["id"]), day_rows)
    badges_owned = {card["key"] for card in badge_cards if card["owned"]}
    panel.update(
        {
            "finished": sum(1 for row in day_rows if row["status"] == "done"),
            "badges_owned": len(badges_owned),
            "repeating": repeating,
            "badges": badge_cards,
            "gear": worn(user),
            "collected": sum(1 for key in item_list(user["owned_items"]) if accessory(key)),
            "collection_size": len(ACCESSORIES),
            "badge_groups": [
                {"name": group, "badges": [card for card in badge_cards if card["group"] == group]}
                for group in BADGE_GROUPS
            ],
            "banner": banner_view(user, badges_owned),
        }
    )
    return panel


def badge_board(user, tasks, day_rows):
    """Every badge with owned, pinned, and (for count badges) progress filled in."""
    earned = {row["badge_key"]: row["earned_at"] for row in database.badges_for(user["id"])}
    pinned = item_list(user.get("pinned_badges"))
    stats = BadgeStats(user, tasks, day_rows)
    cards = []
    for badge in BADGES:
        card = dict(badge, owned=badge["key"] in earned, earned_at=str(earned.get(badge["key"], ""))[:10],
                    pinned=badge["key"] in pinned, progress=None)
        if not card["owned"] and badge["stat"] and badge["target"] > 1:
            current = min(int(stats[badge["stat"]]), badge["target"])
            card["progress"] = {"current": current, "target": badge["target"],
                                "percent": int((100 * current) / badge["target"])}
        cards.append(card)
    return cards


# ---------- Profile banner: wallpaper, title, pinned badges ----------


def banner_view(user, badges_owned=None):
    """Everything needed to draw someone's banner on the profile or the ranks page."""
    if badges_owned is None:
        badges_owned = {row["badge_key"] for row in database.badges_for(user["id"])}
    claims = database.claims_for(user["id"])
    chosen = cosmetics.banner(user.get("banner_key") or cosmetics.DEFAULT_BANNER)
    if not cosmetics.has_card(chosen, user, badges_owned, claims):
        chosen = cosmetics.banner(cosmetics.DEFAULT_BANNER)
    picked_title = cosmetics.title(user.get("title_key") or "")
    if picked_title and not cosmetics.has_card(picked_title, user, badges_owned, claims):
        picked_title = None
    pins = [badge_info(key) for key in item_list(user.get("pinned_badges")) if key in badges_owned]
    return {
        "key": chosen["key"],
        "name": chosen["name"],
        "rarity": chosen["rarity"],
        "serial": claims.get(chosen["key"]),
        "title": picked_title["name"] if picked_title else title_for_level(int(user["level"] or 1)),
        "title_rarity": picked_title["rarity"] if picked_title else "",
        "pins": [pin for pin in pins if pin][:MAX_PINS],
    }


def banner_editor(user):
    """Every banner and title with locked / owned state, and the badges that can be pinned."""
    badges_owned = {row["badge_key"] for row in database.badges_for(user["id"])}
    claims = database.claims_for(user["id"])
    current = banner_view(user, badges_owned)

    def shelf(entries):
        rows = []
        for entry in entries:
            if entry["unlock"] == "soon":
                continue
            rows.append(dict(entry, owned=cosmetics.has_card(entry, user, badges_owned, claims),
                             how=cosmetics.unlock_text(entry), serial=claims.get(entry["key"])))
        return rows

    pinned = item_list(user.get("pinned_badges"))
    return {
        "banner": current,
        "look": look_for(user),
        "banners": shelf(cosmetics.BANNERS),
        "titles": shelf(cosmetics.TITLES),
        "current_title": user.get("title_key") or "",
        "level_title": title_for_level(int(user["level"] or 1)),
        "badges": [dict(badge, pinned=badge["key"] in pinned) for badge in BADGES if badge["key"] in badges_owned],
        "max_pins": MAX_PINS,
    }


def save_banner(user, banner_key, title_key, pins):
    """Save the banner choices. Locked choices are ignored. Returns True if anything changed."""
    badges_owned = {row["badge_key"] for row in database.badges_for(user["id"])}
    claims = database.claims_for(user["id"])
    changes = {}
    chosen = cosmetics.card(banner_key)
    if chosen and chosen["kind"] == "banner" and cosmetics.has_card(chosen, user, badges_owned, claims):
        changes["banner_key"] = banner_key
    if title_key == "":
        changes["title_key"] = ""
    else:
        picked = cosmetics.title(title_key)
        if picked and cosmetics.has_card(picked, user, badges_owned, claims):
            changes["title_key"] = title_key
    kept = []
    for key in pins:
        if key in badges_owned and key not in kept:
            kept.append(key)
    changes["pinned_badges"] = ",".join(kept[:MAX_PINS])
    if all(str(user.get(field) or "") == str(value) for field, value in changes.items()):
        return False
    database.update_user(user["id"], **changes)
    return True


# ---------- Collection: trading cards and limited drops ----------


def collection_view(user):
    """Every card in the set, grouped, plus the limited drops and the teasers."""
    badges_owned = {row["badge_key"] for row in database.badges_for(user["id"])}
    claims = database.claims_for(user["id"])
    holders = {}
    for row in database.collectible_claims():
        holders.setdefault(row["item_key"], []).append({"serial": row["serial"], "username": row["username"]})
    look = look_for(user)
    cards = []
    for entry in cosmetics.ALL_CARDS:
        card = dict(entry, owned=cosmetics.has_card(entry, user, badges_owned, claims),
                    how=cosmetics.unlock_text(entry), serial=claims.get(entry["key"]),
                    rarity_name=cosmetics.CARD_RARITIES[entry["rarity"]]["name"],
                    mark=cosmetics.CARD_RARITIES[entry["rarity"]]["mark"])
        if entry["kind"] == "skin":
            skin = skin_by_id(entry["key"]) if entry["unlock"] != "soon" else None
            card["preview"] = dict(look, body=skin["body"], shade=skin["shade"], aura="") if skin else None
        if entry["unlock"] == "drop":
            taken = holders.get(entry["key"], [])
            card.update(supply=entry["value"], holders=taken, left=max(0, entry["value"] - len(taken)),
                        cost=cosmetics.drop_cost(entry))
        elif entry["unlock"] == "shop":
            card["cost"] = entry["value"]
        cards.append(card)
    owned_count = sum(1 for card in cards if card["owned"])
    obtainable = sum(1 for card in cards if card["unlock"] != "soon")
    return {
        "cards": cards,
        "groups": [
            ("Banners", [card for card in cards if card["kind"] == "banner" and card["unlock"] not in ("drop", "soon")]),
            ("Titles", [card for card in cards if card["kind"] == "title" and card["unlock"] not in ("drop", "soon")]),
        ],
        "drops": [card for card in cards if card["unlock"] == "drop"],
        "soon": [card for card in cards if card["unlock"] == "soon"],
        "owned": owned_count,
        "total": obtainable,
        "showcase": dict(cosmetics.SHOWCASE, kind="crate"),
        "showcase_odds": [{"key": key, "name": cosmetics.CARD_RARITIES[key]["name"], "weight": weight}
                          for key, weight in cosmetics.SHOWCASE_WEIGHTS.items()],
        "refund": cosmetics.SHOWCASE_REFUND,
        "count": cosmetics.CARD_COUNT,
    }


def claim_drop(user, key):
    """Buy the next numbered copy of a limited drop. Returns {"error"} or {"message"}."""
    entry = cosmetics.card(key)
    if not entry or entry["unlock"] != "drop":
        return {"error": "That drop is not available."}
    if key in database.claims_for(user["id"]):
        return {"error": "You already hold a copy of that one."}
    cost = cosmetics.drop_cost(entry)
    if int(user["coins"]) < cost:
        return {"error": f"You need {cost} coins to claim {entry['name']}."}
    serial = database.claim_collectible(key, user["id"], entry["value"], config.stamp())
    if serial is None:
        return {"error": f"Too late. Every copy of {entry['name']} has been claimed."}
    database.add_coins(user["id"], -cost)
    database.add_purchase(user["id"], key, cost, config.stamp())
    database.log_event(user["id"], user["condition"], "drop_claimed",
                       {"item": key, "serial": serial, "cost": cost}, config.stamp())
    return {"message": f"You claimed {entry['name']} #{serial} of {entry['value']}. Nobody else can ever have that number."}


def buy_card(user, key):
    """Buy a banner or title that is sold for coins in the collection."""
    entry = cosmetics.card(key)
    if not entry or entry["unlock"] != "shop":
        return {"error": "That card is not for sale."}
    if key in item_list(user["owned_items"]):
        return {"error": "You already own that."}
    if int(user["coins"]) < entry["value"]:
        return {"error": "You do not have enough coins yet."}
    database.add_coins(user["id"], -entry["value"])
    database.add_purchase(user["id"], key, entry["value"], config.stamp())
    database.update_user(user["id"], owned_items=join_items(item_list(user["owned_items"]) + [key]))
    database.log_event(user["id"], user["condition"], "currency_spent", {"item": key, "cost": entry["value"]}, config.stamp())
    return {"message": f"{entry['name']} is yours. Put it on from your profile banner."}


def open_showcase(user):
    """The showcase crate: a random banner or title. A duplicate refunds coins."""
    crate = cosmetics.SHOWCASE
    if int(user["coins"]) < crate["cost"]:
        return {"error": "You do not have enough coins yet."}
    database.add_coins(user["id"], -crate["cost"])
    database.add_purchase(user["id"], crate["key"], crate["cost"], config.stamp())
    database.log_event(user["id"], user["condition"], "currency_spent", {"item": crate["key"], "cost": crate["cost"]}, config.stamp())
    prize = cosmetics.roll_showcase()
    duplicate = prize["key"] in item_list(user["owned_items"])
    if duplicate:
        database.add_coins(user["id"], cosmetics.SHOWCASE_REFUND)
    else:
        database.update_user(user["id"], owned_items=join_items(item_list(user["owned_items"]) + [prize["key"]]))
    database.log_event(user["id"], user["condition"], "box_opened",
                       {"item": prize["key"], "rarity": prize["rarity"], "duplicate": duplicate, "crate": crate["key"]},
                       config.stamp())
    return {"won": {"key": prize["key"], "name": prize["name"], "kind": prize["kind"], "duplicate": duplicate},
            "rarity": prize["rarity"], "crate": crate["key"]}


def crate_reel(reveal):
    """The spinning strip for a crate that was just opened (see cosmetics.build_reel)."""
    if reveal.get("crate") == cosmetics.SHOWCASE["key"]:
        winner = cosmetics.card(reveal["item"]["key"])
        return cosmetics.build_reel(dict(winner), [dict(entry) for entry in cosmetics.showcase_pool()],
                                    cosmetics.SHOWCASE_WEIGHTS)
    winner = dict(accessory(reveal["item"]["key"]), kind="gear")
    pool = [dict(item, kind="gear") for item in ACCESSORIES]
    return cosmetics.build_reel(winner, pool, {key: value["weight"] for key, value in RARITIES.items()})


def calendar_cells(user, year, month):
    """Build the month grid. Stars are calculated for both groups.

    The plain calendar ignores the star number when it draws the page.
    Saving the number for both groups lets the results stay comparable.
    """
    first = date(year, month, 1)
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    start = first - timedelta(days=first.weekday())
    cells = []
    tasks = database.tasks_for_user(user["id"])
    day_rows = database.task_days_for_user(user["id"])
    today = config.today()
    day = start
    # Six weeks covers every month, including ones that start at the end of a week.
    for _ in range(42):
        done, total = day_counts(tasks, day_rows, day)
        percent = int((100 * done) / total) if total else 0
        cells.append(
            {
                "date": day,
                "iso": day.isoformat(),
                "in_month": day.month == month,
                "is_today": day == today,
                "is_past": day < today,
                "task_count": total,
                "done_count": done,
                "percent": percent,
                # Today's stars are live and can still go up. Future days have none yet.
                "stars": stars_for_percent(percent) if day <= today and total else 0,
            }
        )
        day += timedelta(days=1)
    previous = first - timedelta(days=1)
    return {
        "label": first.strftime("%B %Y"),
        "year": year,
        "month": month,
        "prev_year": previous.year,
        "prev_month": previous.month,
        "next_year": next_month.year,
        "next_month": next_month.month,
        "cells": cells,
        "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    }


def report_for(user, span):
    """Weekly, monthly, or yearly summary for the game report page."""
    today = config.today()
    if span == "month":
        start = today.replace(day=1)
        label = start.strftime("%B %Y")
    elif span == "year":
        start = today.replace(month=1, day=1)
        label = str(today.year)
    else:
        span = "week"
        start = today - timedelta(days=today.weekday())
        label = f"Week of {start.strftime('%d %b %Y')}"
    end = today
    tasks = database.tasks_for_user(user["id"])
    day_rows = database.task_days_for_user(user["id"])
    due = 0
    done = 0
    active = 0
    success_days = []
    day = start
    while day <= end:
        day_done, day_total = day_counts(tasks, day_rows, day)
        due += day_total
        done += day_done
        if day_done > 0:
            active += 1
            success_days.append(day)
        day += timedelta(days=1)
    in_period = [row for row in day_rows if start.isoformat() <= row["day"] <= end.isoformat()]
    covered = [as_date(value) for value in database.freeze_days(user["id"])]
    _current, best_in_period = _streak_between(success_days, covered, start, end)
    xp_rows = database.day_xp_between(user["id"], start.isoformat(), end.isoformat())
    xp = sum(row["xp"] for row in xp_rows)
    if start <= today <= end:
        xp += live_xp(user, tasks, day_rows)
    coins_earned = sum(int(row["coins_awarded"] or 0) for row in in_period)
    coins_earned += database.quest_coins_between(user["id"], start.isoformat(), end.isoformat())
    badge_info = {badge["key"]: badge for badge in BADGES}
    badges = []
    for row in database.badges_for(user["id"]):
        earned_day = str(row["earned_at"])[:10]
        if start.isoformat() <= earned_day <= end.isoformat():
            info = badge_info.get(row["badge_key"], {})
            badges.append(
                {
                    "name": info.get("name", row["badge_key"]),
                    "emoji": info.get("emoji", "🏅"),
                    "earned_at": as_date(earned_day),
                }
            )
    percent = int((100 * done) / due) if due else 0
    return {
        "span": span,
        "label": label,
        "start": start,
        "end": end,
        "completed": done,
        "due": due,
        "percent": percent,
        "active_days": active,
        "best_streak": best_in_period,
        "xp": xp,
        "coins_earned": coins_earned,
        "badges": badges,
        "chart": _report_chart(span, start, today, tasks, day_rows),
    }


def _month_end(first):
    if first.month == 12:
        return date(first.year, 12, 31)
    return date(first.year, first.month + 1, 1) - timedelta(days=1)


def _report_chart(span, start, today, tasks, day_rows):
    """Bars for the report: one per day for a week or month, one per month for a year.

    Each bar shows finished tasks against due tasks. Days after today stay empty.
    """
    bars = []
    if span == "year":
        for month in range(1, 13):
            first = date(start.year, month, 1)
            done = due = 0
            for day in _each_day(first, min(_month_end(first), today)):
                day_done, day_total = day_counts(tasks, day_rows, day)
                done += day_done
                due += day_total
            bars.append({"label": first.strftime("%b"), "title": first.strftime("%B"), "done": done, "due": due, "future": first > today})
    else:
        end = start + timedelta(days=6) if span == "week" else _month_end(start)
        for day in _each_day(start, end):
            done, due = (0, 0) if day > today else day_counts(tasks, day_rows, day)
            label = day.strftime("%a") if span == "week" else str(day.day)
            bars.append({"label": label, "title": day.strftime("%a %d %b"), "done": done, "due": due, "future": day > today})
    peak = max([bar["due"] for bar in bars] + [1])
    for bar in bars:
        bar["due_height"] = int((100 * bar["due"]) / peak)
        bar["done_height"] = int((100 * bar["done"]) / peak)
    return bars


def _each_day(start, end):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def _streak_between(success_days, covered_days, start, end):
    """Longest run of active days inside one report period."""
    success = {day for day in success_days if start <= day <= end}
    covered = {day for day in covered_days if start <= day <= end}
    if not success:
        return 0, 0
    streak = 0
    best = 0
    day = start
    while day <= end:
        if day in success:
            streak += 1
            best = max(best, streak)
        elif day in covered and streak > 0:
            pass
        else:
            streak = 0
        day += timedelta(days=1)
    return streak, best


def owns(user, key):
    return key == "galaxy" or key in item_list(user["owned_items"])


def buy_item(user, key):
    """Spend coins in the shop.

    Returns {"error": text} when nothing was bought. Otherwise it returns
    {"message": text}, plus "won" and "rarity" for a mystery box.
    """
    item = shop_item(key)
    if item is None or item.get("cost") is None:
        return {"error": "That item is not for sale. Try a mystery box."}
    if int(user["level"] or 1) < item.get("level", 1):
        return {"error": f"Reach level {item['level']} to unlock {item['name']}."}
    if item["kind"] in ("accessory", "theme") and owns(user, key):
        return {"error": "You already own that."}
    if item["kind"] == "power" and key != "streak_freeze" and boost_active(user, key):
        return {"error": f"{item['name']} is already running today."}
    if int(user["coins"]) < item["cost"]:
        return {"error": "You do not have enough coins yet."}

    database.add_coins(user["id"], -item["cost"])
    database.add_purchase(user["id"], key, item["cost"], config.stamp())
    database.log_event(user["id"], user["condition"], "currency_spent", {"item": key, "cost": item["cost"]}, config.stamp())

    if item["kind"] == "box":
        return open_box(user)
    if item["kind"] == "accessory":
        _give(user, item)
        return {"message": f"{item['emoji']} {item['name']} bought. Your avatar is wearing it."}
    if item["kind"] == "theme":
        owned = item_list(user["owned_items"]) + [key]
        database.update_user(user["id"], owned_items=join_items(owned), game_theme=key)
        return {"message": f"{item['emoji']} {item['name']} theme is on."}
    if key != "streak_freeze":
        database.add_boost(user["id"], key, config.today().isoformat(), config.stamp())
        return {"message": f"{item['emoji']} {item['name']} is running until midnight."}
    return {"message": f"{item['emoji']} {item['name']} is in your pocket."}


def open_box(user):
    """Pick a rarity by its chance, then a random item of that rarity.

    A duplicate pays back BOX_REFUND coins instead.
    """
    names = list(RARITIES)
    rarity = random.choices(names, weights=[RARITIES[name]["weight"] for name in names])[0]
    item = random.choice([entry for entry in ACCESSORIES if entry["rarity"] == rarity])
    duplicate = owns(user, item["key"])
    if duplicate:
        database.add_coins(user["id"], BOX_REFUND)
    else:
        _give(user, item)
    database.log_event(
        user["id"], user["condition"], "box_opened",
        {"item": item["key"], "rarity": rarity, "duplicate": duplicate}, config.stamp(),
    )
    label = RARITIES[rarity]["name"]
    if duplicate:
        message = f"{item['emoji']} {label} {item['name']}, but you already had it. {BOX_REFUND} 🪙 came back."
    else:
        message = f"{item['emoji']} {label} {item['name']}! Your avatar is wearing it."
    return {"message": message, "won": dict(item, duplicate=duplicate), "rarity": rarity, "crate": BOX["key"]}


def _give(user, item):
    owned = item_list(user["owned_items"]) + [item["key"]]
    database.update_user(user["id"], owned_items=join_items(owned))
    wear(dict(user, owned_items=join_items(owned)), item["slot"], item["key"])


def wear(user, slot, key):
    """Put one owned item in a slot, or empty the slot when key is blank."""
    if slot not in SLOTS:
        return False
    item = accessory(key) if key else None
    if key and (item is None or item["slot"] != slot or not owns(user, key)):
        return False
    kept = [
        other for other in item_list(user["equipped_items"])
        if accessory(other) and accessory(other)["slot"] != slot
    ]
    if item:
        kept.append(key)
    database.update_user(user["id"], equipped_items=join_items(kept))
    return True


def set_avatar(user, avatar_id):
    skin = next((item for item in SKINS if item["id"] == avatar_id), None)
    if skin is None or skin["level"] > int(user["level"] or 1):
        return False
    if skin.get("drop") and avatar_id not in database.claims_for(user["id"]):
        return False
    database.update_user(user["id"], avatar_id=avatar_id)
    return True


def set_theme(user, key):
    if not _find(THEMES, key) or not owns(user, key):
        return False
    database.update_user(user["id"], game_theme=key)
    return True


def locker(user):
    """Everything for the avatar page: faces, every slot, and themes."""
    gear = worn(user)
    level = int(user["level"] or 1)
    look = look_for(user)
    slots = []
    for slot, label in SLOTS.items():
        items = [
            dict(item, owned=owns(user, item["key"]), perk=perk_text(item), preview=try_on(look, slot, item["key"]))
            for item in ACCESSORIES
            if item["slot"] == slot
        ]
        slots.append({"key": slot, "name": label, "items": items, "worn": gear.get(slot), "bare": try_on(look, slot, "")})
    current = skin_by_id(user["avatar_id"])["id"]
    claims = database.claims_for(user["id"])
    return {
        "look": look,
        "bonus": gear_bonus(user),
        # Limited-drop skins only show up for the people holding a copy.
        "skins": [
            dict(skin, locked=skin["level"] > level, current=skin["id"] == current,
                 preview=dict(look, body=skin["body"], shade=skin["shade"], aura=""))
            for skin in SKINS
            if not skin.get("drop") or skin["id"] in claims
        ],
        "slots": slots,
        "themes": [dict(entry, owned=owns(user, entry["key"])) for entry in THEMES],
        "current_theme": user["game_theme"] or "galaxy",
    }


def shop_view(user):
    """The shop shelves, with owned, locked, and running flags filled in."""
    level = int(user["level"] or 1)
    look = look_for(user)

    def shelf(items, kind):
        rows = []
        for item in items:
            rows.append(dict(
                item,
                kind=kind,
                preview=try_on(look, item["slot"], item["key"]) if kind == "accessory" else None,
                owned=kind in ("accessory", "theme") and owns(user, item["key"]),
                locked=item.get("level", 1) > level,
                running=kind == "power" and item["key"] != "streak_freeze" and boost_active(user, item["key"]),
                perk=perk_text(item),
            ))
        return rows

    odds = [{"key": key, "name": value["name"], "weight": value["weight"]} for key, value in RARITIES.items()]
    return {
        "box": dict(BOX, kind="box"),
        "odds": odds,
        "refund": BOX_REFUND,
        "powerups": shelf(POWERUPS, "power"),
        "accessories": shelf([item for item in ACCESSORIES if item["cost"] is not None], "accessory"),
        "box_only": shelf([item for item in ACCESSORIES if item["cost"] is None], "accessory"),
        "themes": shelf([entry for entry in THEMES if entry["cost"]], "theme"),
    }


def leaderboard(span):
    """Game accounts ranked by XP this week (Monday to today) or of all time."""
    today = config.today()
    monday = today - timedelta(days=today.weekday())
    rows = []
    for person in database.all_users():
        if person["condition"] != "game":
            continue
        # Lock in any finished days first, so someone who has not visited is not short-changed.
        close_past_days(person)
        person = database.user_by_id(person["id"])
        tasks = database.tasks_for_user(person["id"])
        day_rows = database.task_days_for_user(person["id"])
        today_xp = live_xp(person, tasks, day_rows)
        if span == "all":
            xp = int(person["xp"]) + today_xp
        else:
            saved = database.day_xp_between(person["id"], monday.isoformat(), today.isoformat())
            xp = sum(row["xp"] for row in saved) + today_xp
        rows.append({
            "id": person["id"],
            "username": person["username"],
            "level": level_progress(int(person["xp"]) + today_xp)["level"],
            "xp": xp,
            "streak": person["streak_current"],
            "look": look_for(person),
            "banner": banner_view(person),
        })
    rows.sort(key=lambda row: (-row["xp"], -row["level"], row["username"].lower()))
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
    return rows


def due_reminders(user):
    """Unfinished tasks whose reminder time has already passed today."""
    today = config.today()
    current = config.now().strftime("%H:%M")
    reminders = []
    for item in materialize_day(user["id"], today):
        reminder = item["task"]["reminder_time"]
        day_row = item["day"]
        if not reminder or day_row["status"] == "done" or day_row["reminder_dismissed"]:
            continue
        if reminder <= current:
            reminders.append(
                {
                    "id": day_row["id"],
                    "title": item["task"]["title"],
                    "time": reminder,
                }
            )
    return reminders
