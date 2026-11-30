"""Game design only: the daily quest catalogue.

Each person gets three quests a day: one easy, one medium, one hard. The
picks are random per person and per day, and are saved the first time the
day is seen, so the list stays the same until midnight. Quests that could
no longer be finished (such as "before 9 AM" when it is already 10) and
quests that would be finished the moment they appear are skipped.

The admin can add event quests for a day or a range of days. They show
for every game account on top of the three daily ones.

Every quest is "reach TARGET on METRIC today". The metrics are counted from
the same rows the rest of the site saves: task ticks, new tasks, visits,
and page views.
"""

import json
import random
from datetime import datetime, timedelta

import config
import database

# metric: (one-line description for the admin form, unit word)
METRICS = {
    "finished": ("Tasks ticked today, whatever day they were due", "tasks"),
    "clear": ("1 when every task due today is finished (needs at least one task due)", "day"),
    "clear_size": ("Size of today's list, counted only once all of it is finished", "tasks"),
    "percent": ("Share of today's due tasks that are finished", "%"),
    "morning": ("Tasks ticked before 12:00", "tasks"),
    "early": ("Tasks ticked before 09:00", "tasks"),
    "afternoon": ("Tasks ticked between 12:00 and 17:59", "tasks"),
    "evening": ("Tasks ticked at 18:00 or later", "tasks"),
    "added": ("New tasks added today", "tasks"),
    "planned": ("New tasks added today for a later day", "tasks"),
    "tomorrow": ("Tasks due tomorrow (any added so far)", "tasks"),
    "days_planned": ("Different future days given a new task today", "days"),
    "reminders": ("New tasks added today with a reminder", "tasks"),
    "repeating_added": ("New repeating tasks added today", "tasks"),
    "notes_added": ("New tasks added today with notes", "tasks"),
    "repeat_done": ("Repeating tasks ticked today", "tasks"),
    "backlog": ("Tasks from an earlier day ticked today", "tasks"),
    "ahead": ("Tasks due on a later day ticked today", "tasks"),
    "quick": ("Tasks ticked within an hour of being added", "tasks"),
    "burst": ("Most tasks ticked inside any single hour today", "tasks"),
    "notes_done": ("Tasks with notes ticked today", "tasks"),
    "reminder_done": ("Tasks with a reminder ticked today", "tasks"),
    "on_time": ("Tasks due today ticked before their reminder time", "tasks"),
    "xp": ("XP earned today", "XP"),
    "coins": ("Coins earned from tasks today (quest coins not counted)", "coins"),
    "streak": ("Current streak in days", "days"),
    "visits": ("Separate visits today (a visit ends after 30 minutes away)", "visits"),
    "pages": ("Different pages opened today", "pages"),
    "page_calendar": ("Opened the calendar today", "visit"),
    "page_report": ("Opened the report today", "visit"),
    "page_leaderboard": ("Opened the ranks page today", "visit"),
    "page_avatar": ("Opened the avatar page today", "visit"),
    "page_shop": ("Opened the shop today", "visit"),
    "page_collection": ("Opened the collection today", "visit"),
    "page_profile": ("Opened the profile today", "visit"),
    "edited": ("Tasks edited today", "tasks"),
    "rescheduled": ("Missed tasks moved to today", "tasks"),
    "gear": ("Times the avatar's gear was changed today", "changes"),
}

DIFFICULTY = {
    "easy": {"name": "Easy", "reward": 15},
    "medium": {"name": "Medium", "reward": 25},
    "hard": {"name": "Hard", "reward": 40},
}

# (metric, emoji, name with {n}, name when n is 1 or None, [(target, difficulty), ...])
_FAMILIES = [
    ("finished", "⚡", "Finish {n} tasks", "Finish a task",
     [(1, "easy"), (2, "easy"), (3, "medium"), (4, "medium"), (5, "medium"), (6, "hard"), (8, "hard"), (10, "hard")]),
    ("clear", "🧹", None, "Finish every task due today", [(1, "medium")]),
    ("clear_size", "🌟", "Clear a list of {n} or more tasks", None, [(3, "medium"), (5, "hard"), (8, "hard")]),
    ("percent", "📊", "Finish {n}% of today's list", None, [(50, "easy"), (75, "medium")]),
    ("morning", "☀️", "Finish {n} tasks before noon", "Finish a task before noon",
     [(1, "easy"), (2, "medium"), (3, "medium"), (5, "hard")]),
    ("early", "🌅", "Finish {n} tasks before 9 AM", "Finish a task before 9 AM", [(1, "medium"), (2, "hard"), (3, "hard")]),
    ("afternoon", "🌤️", "Finish {n} tasks between 12 and 6 PM", "Finish a task between 12 and 6 PM",
     [(1, "easy"), (2, "medium"), (4, "hard")]),
    ("evening", "🌙", "Finish {n} tasks after 6 PM", "Finish a task after 6 PM", [(1, "easy"), (2, "medium"), (3, "hard")]),
    ("added", "➕", "Add {n} new tasks", "Add a new task", [(1, "easy"), (2, "easy"), (3, "medium"), (5, "hard")]),
    ("planned", "🗓️", "Plan {n} tasks for a later day", "Add a task for a future day", [(1, "easy"), (2, "medium"), (4, "hard")]),
    ("tomorrow", "🔮", "Line up {n} tasks for tomorrow", "Line up a task for tomorrow", [(1, "easy"), (3, "medium"), (5, "hard")]),
    ("days_planned", "🧭", "Plan tasks on {n} different future days", None, [(2, "medium"), (3, "hard"), (5, "hard")]),
    ("reminders", "⏰", "Add {n} tasks with a reminder", "Add a task with a reminder", [(1, "easy"), (2, "medium"), (3, "hard")]),
    ("repeating_added", "🔁", "Create {n} repeating tasks", "Create a repeating task", [(1, "medium"), (2, "hard")]),
    ("notes_added", "📝", "Add notes to {n} new tasks", "Add a task with notes", [(1, "easy"), (2, "medium"), (3, "hard")]),
    ("repeat_done", "♻️", "Finish {n} repeating tasks", "Finish a repeating task", [(1, "easy"), (2, "medium"), (3, "hard")]),
    ("backlog", "🧯", "Clear {n} tasks left from earlier days", "Clear a task left from an earlier day",
     [(1, "medium"), (2, "hard"), (3, "hard")]),
    ("ahead", "🏃", "Get ahead: finish {n} tasks due later", "Get ahead: finish a task due later",
     [(1, "medium"), (2, "hard"), (3, "hard")]),
    ("quick", "⏱️", "Finish {n} tasks within an hour of adding them", "Finish a task within an hour of adding it",
     [(1, "easy"), (2, "medium"), (3, "medium"), (5, "hard")]),
    ("burst", "💥", "Finish {n} tasks inside one hour", None, [(2, "easy"), (3, "medium"), (4, "medium"), (6, "hard")]),
    ("notes_done", "📋", "Finish {n} tasks that have notes", "Finish a task that has notes", [(1, "easy"), (2, "medium"), (3, "hard")]),
    ("reminder_done", "🔔", "Finish {n} tasks that have a reminder", "Finish a task that has a reminder",
     [(1, "easy"), (2, "medium"), (3, "hard")]),
    ("on_time", "🎯", "Beat the reminder on {n} tasks", "Finish a task before its reminder goes off",
     [(1, "medium"), (2, "hard"), (3, "hard")]),
    ("xp", "✨", "Earn {n} XP today", None, [(25, "easy"), (50, "easy"), (75, "medium"), (100, "hard")]),
    ("coins", "🪙", "Earn {n} coins from tasks", None, [(20, "easy"), (40, "medium"), (60, "medium"), (100, "hard")]),
    ("streak", "🔥", "Keep a {n}-day streak going", None,
     [(2, "easy"), (3, "easy"), (5, "medium"), (7, "medium"), (14, "hard"), (30, "hard")]),
    ("visits", "🚪", "Come back {n} separate times today", None, [(2, "medium"), (3, "hard")]),
    ("pages", "🗺️", "Open {n} different pages", None, [(3, "easy"), (5, "medium"), (7, "hard")]),
    ("page_calendar", "📅", None, "Check your calendar", [(1, "easy")]),
    ("page_report", "📈", None, "Look at your report", [(1, "easy")]),
    ("page_leaderboard", "🏅", None, "See where you rank", [(1, "easy")]),
    ("page_avatar", "🪞", None, "Visit your avatar", [(1, "easy")]),
    ("page_shop", "🛍️", None, "Browse the shop", [(1, "easy")]),
    ("page_collection", "🃏", None, "Look through your card collection", [(1, "easy")]),
    ("page_profile", "🪪", None, "Admire your profile banner", [(1, "easy")]),
    ("edited", "✏️", "Edit {n} tasks", "Edit a task", [(1, "easy"), (2, "medium"), (3, "hard")]),
    ("rescheduled", "🛟", "Rescue {n} missed tasks by moving them to today", "Rescue a missed task by moving it to today",
     [(1, "medium")]),
    ("gear", "🧢", "Change your avatar's gear {n} times", "Change your avatar's gear", [(1, "easy"), (3, "medium")]),
]


def _build_catalogue():
    catalogue = []
    for metric, emoji, many, one, targets in _FAMILIES:
        for target, difficulty in targets:
            name = one if (target == 1 and one) or not many else many.format(n=target)
            catalogue.append({
                "key": f"{metric}_{target}",
                "metric": metric,
                "emoji": emoji,
                "name": name,
                "target": target,
                "difficulty": difficulty,
            })
    return catalogue


CATALOGUE = _build_catalogue()
BY_KEY = {quest["key"]: quest for quest in CATALOGUE}
SLOTS = ("easy", "medium", "hard")

# The quests from before the catalogue, so old claims still have a name.
OLD_QUESTS = {
    "complete_3": "Finish 3 tasks today",
    "plan_future": "Add a task for a future day",
    "clear_today": "Finish every task due today",
}

# Quests tied to the clock: the last hour they can still be picked in.
LAST_PICK_HOUR = {"early": 7, "morning": 10, "afternoon": 16, "visits": 19}


def quest_name(key):
    if key in BY_KEY:
        return BY_KEY[key]["name"]
    if key.startswith("custom_"):
        row = database.custom_quest(int(key[7:])) if key[7:].isdigit() else None
        return row["title"] if row else "Event quest"
    return OLD_QUESTS.get(key, key)


# ---------- Counting ----------


def _time(value):
    return datetime.fromisoformat(value) if value else None


def day_metrics(user, day, tasks, day_rows, today_xp, streak):
    """Every metric for one person on one day."""
    iso = day.isoformat()
    by_id = {task["id"]: task for task in tasks}

    ticked = []
    for row in day_rows:
        if row["status"] == "done" and str(row["completed_at"] or "")[:10] == iso and row["task_id"] in by_id:
            ticked.append((by_id[row["task_id"]], row, _time(row["completed_at"])))
    hours = [moment.hour for _task, _row, moment in ticked]

    added = [task for task in tasks if str(task["created_at"])[:10] == iso]
    future = [task for task in added if task["due_date"] > iso]

    from gamification import day_counts, occurs_on  # Avoids a circular import at load time.
    done, total = day_counts(tasks, day_rows, day)

    times = sorted(moment for _task, _row, moment in ticked)
    burst = 0
    start = 0
    for end in range(len(times)):
        while times[end] - times[start] > timedelta(hours=1):
            start += 1
        burst = max(burst, end - start + 1)

    events = database.events_for_user_on(user["id"], iso)
    pages = set()
    counts = {}
    for event in events:
        counts[event["event_type"]] = counts.get(event["event_type"], 0) + 1
        if event["event_type"] == "page_view":
            try:
                pages.add(json.loads(event["metadata"] or "{}").get("page"))
            except ValueError:
                pass
    pages.discard(None)

    metrics = {
        "finished": len(ticked),
        "clear": 1 if total and done == total else 0,
        "clear_size": total if total and done == total else 0,
        "percent": int((100 * done) / total) if total else 0,
        "morning": sum(1 for hour in hours if hour < 12),
        "early": sum(1 for hour in hours if hour < 9),
        "afternoon": sum(1 for hour in hours if 12 <= hour < 18),
        "evening": sum(1 for hour in hours if hour >= 18),
        "added": len(added),
        "planned": len(future),
        "tomorrow": sum(1 for task in tasks if occurs_on(task, day + timedelta(days=1))),
        "days_planned": len({task["due_date"] for task in future}),
        "reminders": sum(1 for task in added if task["reminder_time"]),
        "repeating_added": sum(1 for task in added if task["repeat_rule"] != "none"),
        "notes_added": sum(1 for task in added if task["notes"]),
        "repeat_done": sum(1 for task, _row, _m in ticked if task["repeat_rule"] != "none"),
        "backlog": sum(1 for _task, row, _m in ticked if row["day"] < iso),
        "ahead": sum(1 for _task, row, _m in ticked if row["day"] > iso),
        "quick": sum(1 for task, _row, moment in ticked
                     if timedelta(0) <= moment - _time(task["created_at"]) <= timedelta(hours=1)),
        "burst": burst,
        "notes_done": sum(1 for task, _row, _m in ticked if task["notes"]),
        "reminder_done": sum(1 for task, _row, _m in ticked if task["reminder_time"]),
        "on_time": sum(1 for task, row, moment in ticked
                       if task["reminder_time"] and row["day"] == iso and moment.strftime("%H:%M") <= task["reminder_time"]),
        "xp": today_xp,
        "coins": sum(int(row["coins_awarded"] or 0) for _task, row, _m in ticked),
        "streak": streak,
        "visits": database.sessions_started_on(user["id"], iso),
        "pages": len(pages),
        "edited": counts.get("task_edited", 0),
        "rescheduled": counts.get("task_rescheduled", 0),
        "gear": counts.get("item_worn", 0),
    }
    for page in ("calendar", "report", "leaderboard", "avatar", "shop", "collection", "profile"):
        metrics["page_" + page] = 1 if page in pages else 0
    return metrics


# ---------- Picking ----------


def _can_pick(quest, metrics, user, now):
    metric = quest["metric"]
    if metric in LAST_PICK_HOUR and now.hour > LAST_PICK_HOUR[metric]:
        return False
    if metric == "streak" and quest["target"] > int(user["streak_current"] or 0) + 1:
        return False
    # A quest that is already met would pay out the moment it appears.
    return metrics.get(metric, 0) < quest["target"]


def daily_picks(user, day, metrics, create=True):
    """The three quest keys for this person and day, picking and saving them if needed.

    create=False only reads: the admin dashboard settles every account, and
    that must not hand quests to someone who has not opened the site today.
    """
    iso = day.isoformat()
    picks = database.quest_picks(user["id"], iso)
    if all(slot in picks for slot in SLOTS) or not create:
        return picks
    rng = random.Random(f"{user['id']}:{iso}")
    now = config.now()
    used_metrics = {BY_KEY[key]["metric"] for key in picks.values() if key in BY_KEY}
    for slot in SLOTS:
        if slot in picks:
            continue
        options = [quest for quest in CATALOGUE
                   if quest["difficulty"] == slot and quest["metric"] not in used_metrics
                   and _can_pick(quest, metrics, user, now)]
        if not options:
            options = [quest for quest in CATALOGUE if quest["difficulty"] == slot]
        choice = rng.choice(options)
        used_metrics.add(choice["metric"])
        database.save_quest_pick(user["id"], iso, slot, choice["key"])
    return database.quest_picks(user["id"], iso)


def todays_quests(user, day, metrics, create=True):
    """The day's daily quests plus any event quests, with progress filled in."""
    picks = daily_picks(user, day, metrics, create)
    quests = []
    for slot in SLOTS:
        quest = BY_KEY.get(picks.get(slot))
        if quest:
            quests.append(dict(quest, reward=DIFFICULTY[slot]["reward"], event=False))
    for row in database.custom_quests_on(day.isoformat()):
        if row["metric"] not in METRICS:
            continue
        quests.append({
            "key": f"custom_{row['id']}",
            "metric": row["metric"],
            "emoji": row["emoji"] or "⭐",
            "name": row["title"],
            "target": max(1, int(row["target"])),
            "difficulty": "event",
            "reward": int(row["reward"]),
            "event": True,
            "ends": row["end_day"],
        })
    for quest in quests:
        value = metrics.get(quest["metric"], 0)
        quest["step"] = min(value, quest["target"])
        quest["done"] = value >= quest["target"]
        quest["percent"] = int((100 * quest["step"]) / quest["target"]) if quest["target"] else 0
    return quests
