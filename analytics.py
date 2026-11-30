"""Numbers for the admin dashboard.

Both designs write the same kind of rows. This file only reads them and
turns them into the comparison: consistency, engagement,
retention, and which features people used.
"""

import csv
import io
import json
import math
import statistics
from datetime import datetime, timedelta

import config
import cosmetics
import database
import gamification
import quests

# A forgotten tab should not look like a 3-day visit.
MAX_SESSION_SECONDS = 4 * 60 * 60
# Walking every day since an old due date would make the dashboard slow.
MAX_HISTORY_DAYS = 366
# How many days the activity charts show.
CHART_DAYS = 30

GROUPS = ("plain", "game")


def dashboard():
    """Everything the admin page shows."""
    today = config.today()
    users = database.all_users()
    tasks_by_user = _group(database.all_tasks(), "user_id")
    days_by_user = _group(database.all_task_days(), "user_id")
    sessions_by_user = _group(database.all_sessions(), "user_id")
    events = database.all_events()
    events_by_user = _group(events, "user_id")

    people = [
        _person_row(
            user,
            tasks_by_user.get(user["id"], []),
            days_by_user.get(user["id"], []),
            sessions_by_user.get(user["id"], []),
            events_by_user.get(user["id"], []),
            today,
        )
        for user in users
    ]

    event_counts = {"plain": {}, "game": {}}
    for event in events:
        bucket = event_counts.setdefault(event["condition"], {})
        bucket[event["event_type"]] = bucket.get(event["event_type"], 0) + 1

    return {
        "people": people,
        "kpis": _kpis(users, people, events, days_by_user, sessions_by_user, today),
        "glance": _glance(people),
        "charts": _charts(users, people, events, days_by_user, tasks_by_user, today),
        "economy": _economy(users, events, today),
        "sizes": {group: sum(1 for person in people if person["condition"] == group) for group in GROUPS},
        "measures": _measures(people),
        "funnel": _funnel(people),
        "daily": _daily(users, events, days_by_user, today),
        "game_extras": _game_extras(events),
        "event_counts": event_counts,
        "event_types": sorted({event["event_type"] for event in events}),
    }


# ---------- One row per person ----------


def _person_row(user, tasks, day_rows, sessions, events, today):
    today_iso = today.isoformat()
    finished = [row for row in day_rows if row["status"] == "done" and row["day"] <= today_iso]
    lengths = [_session_seconds(row) for row in sessions]
    due, done = _due_and_done(tasks, day_rows, today)
    signup_day = str(user["created_at"])[:10]
    visit_days = {str(event["created_at"])[:10] for event in events}
    week_ago = (today - timedelta(days=6)).isoformat()
    return {
        "id": user["id"],
        "username": user["username"],
        "condition": user["condition"],
        "signed_up": signup_day,
        "email": user["email"] or "",
        "tasks_created": len(tasks),
        "completions": len(finished),
        "active_days": len({row["day"] for row in finished}),
        "streak_current": user["streak_current"],
        "streak_max": user["streak_max"],
        "completion_rate": round((100 * done) / due, 1) if due else None,
        "due_total": due,
        "done_total": done,
        "visit_days": visit_days,
        "sessions": len(sessions),
        "avg_session_minutes": round((sum(lengths) / len(lengths)) / 60, 1) if lengths else None,
        "total_minutes": round(sum(lengths) / 60, 1),
        "interactions": len(events),
        "days_visited": len(visit_days),
        "returned": 100 if any(day > signup_day for day in visit_days) else 0,
        "active_week": 100 if any(day >= week_ago for day in visit_days) else 0,
        "reminders_set": sum(1 for task in tasks if task["reminder_time"]),
        "repeating_tasks": sum(1 for task in tasks if task["repeat_rule"] != "none"),
        "last_seen": max(visit_days) if visit_days else "",
    }


def _due_and_done(tasks, day_rows, today):
    if not tasks:
        return 0, 0
    start = min(gamification.as_date(task["due_date"]) for task in tasks)
    start = max(start, today - timedelta(days=MAX_HISTORY_DAYS))
    done_keys = {(row["task_id"], row["day"]) for row in day_rows if row["status"] == "done"}
    due = 0
    done = 0
    day = start
    while day <= today:
        for task in tasks:
            if gamification.occurs_on(task, day):
                due += 1
                if (task["id"], day.isoformat()) in done_keys:
                    done += 1
        day += timedelta(days=1)
    return due, done


# ---------- Comparison table ----------

# (section, label, field on the person row, how to show it, note)
MEASURES = [
    ("Consistency", "Active days (days with a finished task)", "active_days", "number",
     "distinct due-days, up to today, with at least one finished task"),
    ("Consistency", "Current streak", "streak_current", "number",
     "days in a row ending today or yesterday with a finished task; freezes bridge gaps"),
    ("Consistency", "Best streak", "streak_max", "number", "longest run of such days so far"),
    ("Consistency", "Share of due tasks finished", "completion_rate", "percent",
     "finished ÷ due task-days up to today; people with no tasks are left out"),
    ("Engagement", "Visits", "sessions", "number", "a visit starts at login or after 30 minutes away"),
    ("Engagement", "Average visit length (minutes)", "avg_session_minutes", "number",
     "first to last moment a page was on screen, capped at 4 hours"),
    ("Engagement", "Total time on the site (minutes)", "total_minutes", "number", "sum of all visit lengths"),
    ("Engagement", "Different days visited", "days_visited", "number", "calendar days with any recorded action"),
    ("Engagement", "Recorded actions", "interactions", "number", "every page open, tick, add, edit, and purchase saved"),
    ("Retention", "Came back on a later day", "returned", "percent", "share of people with an action after their sign-up day"),
    ("Retention", "Visited in the last 7 days", "active_week", "percent", "share of people with an action in the last 7 days"),
    ("Feature use", "Tasks created", "tasks_created", "number", "tasks currently saved (deleted tasks are not counted)"),
    ("Feature use", "Tasks with a reminder", "reminders_set", "number", "saved tasks that have a reminder time"),
    ("Feature use", "Repeating tasks", "repeating_tasks", "number", "saved tasks set to repeat"),
]


def _measures(people):
    rows = []
    for section, label, field, kind, note in MEASURES:
        values = {
            group: [person[field] for person in people if person["condition"] == group and person[field] is not None]
            for group in GROUPS
        }
        effect = effect_size(values["plain"], values["game"])
        rows.append({
            "section": section,
            "label": label,
            "kind": kind,
            "note": note,
            "plain": _mean(values["plain"]),
            "game": _mean(values["game"]),
            "plain_median": _median(values["plain"]),
            "game_median": _median(values["game"]),
            "plain_n": len(values["plain"]),
            "game_n": len(values["game"]),
            "effect": effect,
            "effect_word": effect_word(effect),
        })
    return rows


def effect_size(plain, game):
    """Cohen's d: the gap between the two averages, in standard deviations.

    Positive means the game design is higher. About 0.2 is small, 0.5 is
    medium, and 0.8 or more is large. Needs at least 2 people per design.
    """
    if len(plain) < 2 or len(game) < 2:
        return None
    pooled = math.sqrt(
        ((len(plain) - 1) * statistics.variance(plain) + (len(game) - 1) * statistics.variance(game))
        / (len(plain) + len(game) - 2)
    )
    if pooled == 0:
        return None
    return round((statistics.mean(game) - statistics.mean(plain)) / pooled, 2)


def effect_word(effect):
    if effect is None:
        return ""
    size = abs(effect)
    if size < 0.2:
        return "tiny"
    if size < 0.5:
        return "small"
    if size < 0.8:
        return "medium"
    return "large"


# ---------- Funnel, daily activity, and game extras ----------


def _funnel(people):
    steps = [
        ("Signed up", lambda person: True),
        ("Added a task", lambda person: person["tasks_created"] > 0),
        ("Finished a task", lambda person: person["completions"] > 0),
        ("Came back on a later day", lambda person: person["returned"] > 0),
        ("Finished tasks on 3 or more days", lambda person: person["active_days"] >= 3),
    ]
    rows = []
    for label, test in steps:
        row = {"label": label}
        for group in GROUPS:
            members = [person for person in people if person["condition"] == group]
            count = sum(1 for person in members if test(person))
            row[group] = count
            row[group + "_percent"] = round((100 * count) / len(members)) if members else 0
        rows.append(row)
    return rows


def _daily(users, events, days_by_user, today):
    """Last 30 days: share of each design that visited, and tasks finished per person."""
    condition_of = {user["id"]: user["condition"] for user in users}
    joined = {user["id"]: str(user["created_at"])[:10] for user in users}
    visitors = {}
    for event in events:
        day = str(event["created_at"])[:10]
        visitors.setdefault(day, set()).add(event["user_id"])
    finished = {}
    for user_id, rows in days_by_user.items():
        for row in rows:
            if row["status"] == "done" and row["completed_at"]:
                key = (str(row["completed_at"])[:10], condition_of.get(user_id))
                finished[key] = finished.get(key, 0) + 1

    bars = []
    for offset in range(CHART_DAYS - 1, -1, -1):
        day = today - timedelta(days=offset)
        iso = day.isoformat()
        bar = {"label": str(day.day), "title": day.strftime("%a %d %b")}
        for group in GROUPS:
            members = [user_id for user_id, cond in condition_of.items() if cond == group and joined[user_id] <= iso]
            came = sum(1 for user_id in members if user_id in visitors.get(iso, set()))
            bar[group + "_active"] = round((100 * came) / len(members)) if members else 0
            bar[group + "_done"] = round(finished.get((iso, group), 0) / len(members), 2) if members else 0
        bars.append(bar)
    peak_done = max([bar[group + "_done"] for bar in bars for group in GROUPS] + [0.01])
    for bar in bars:
        for group in GROUPS:
            bar[group + "_done_height"] = int((100 * bar[group + "_done"]) / peak_done)
    return {"bars": bars, "peak_done": peak_done}


def _game_extras(events):
    """Shop and reward numbers. Only the game design has these features."""
    game = [event for event in events if event["condition"] == "game"]

    def count(event_type, page=None):
        total = 0
        for event in game:
            if event["event_type"] != event_type:
                continue
            if page and json.loads(event["metadata"] or "{}").get("page") != page:
                continue
            total += 1
        return total

    spent = 0
    for event in game:
        if event["event_type"] == "currency_spent":
            spent += int(json.loads(event["metadata"] or "{}").get("cost", 0))
    return [
        ("Coins spent", spent),
        ("Mystery boxes opened", count("box_opened")),
        ("Items worn or changed", count("item_worn")),
        ("Avatars changed", count("avatar_changed")),
        ("Themes changed", count("theme_changed")),
        ("Quests completed", count("quest_completed")),
        ("Badges earned", count("badge_earned")),
        ("Level-ups", count("level_up")),
        ("Shop opened", count("page_view", "shop")),
        ("Leaderboard opened", count("page_view", "leaderboard")),
        ("Avatar page opened", count("page_view", "avatar")),
        ("Report opened", count("page_view", "report")),
    ]


# ---------- Headline numbers (KPIs) ----------


def _split(people, value):
    """value(list of people) for everyone, then for each design."""
    result = {"all": value(people)}
    for group in GROUPS:
        result[group] = value([person for person in people if person["condition"] == group])
    return result


def _share(part, whole):
    return round((100 * part) / whole) if whole else None


def _glance(people):
    """Three plain-language highlights for the top of the overview."""
    share = _split(people, lambda group: _share(sum(1 for p in group if p["active_week"]), len(group)))
    due = sum(p["due_total"] for p in people)
    quiet = [p["username"] for p in people if not p["active_week"]]
    plain, game = share["plain"], share["game"]
    if plain is None or game is None or plain == game:
        leader = None
    else:
        leader = "game" if game > plain else "plain"
    return {
        "leader": leader,
        "active_share": share,
        "completion": _share(sum(p["done_total"] for p in people), due),
        "quiet": quiet,
    }


def _kpis(users, people, events, days_by_user, sessions_by_user, today):
    """The tiles at the top of the dashboard. Each has a one-line note on how it is counted."""
    iso = today.isoformat()
    week = [(today - timedelta(days=offset)).isoformat() for offset in range(7)]
    prev_week = [(today - timedelta(days=offset)).isoformat() for offset in range(7, 14)]

    def active_on(days):
        return lambda group: sum(1 for person in group if person["visit_days"] & set(days))

    def stickiness(group):
        weekly = active_on(week)(group)
        if not weekly:
            return None
        daily = sum(active_on([day])(group) for day in week) / 7
        return round((100 * daily) / weekly)

    finished_on = {}
    for user in users:
        for row in days_by_user.get(user["id"], []):
            if row["status"] == "done" and row["completed_at"]:
                finished_on.setdefault(user["id"], []).append(str(row["completed_at"])[:10])

    def finished(days):
        return lambda group: sum(1 for person in group for day in finished_on.get(person["id"], []) if day in days)

    def completion(group):
        return _share(sum(p["done_total"] for p in group), sum(p["due_total"] for p in group))

    def visit_minutes(group):
        lengths = [_session_seconds(row) for person in group for row in sessions_by_user.get(person["id"], [])]
        return round(sum(lengths) / len(lengths) / 60, 1) if lengths else None

    def came_back(gap, exact):
        def value(group):
            eligible = [p for p in group if (today - gamification.as_date(p["signed_up"])).days >= gap]
            hits = 0
            for person in eligible:
                target = (gamification.as_date(person["signed_up"]) + timedelta(days=gap)).isoformat()
                days = person["visit_days"]
                if (target in days) if exact else any(day >= target for day in days):
                    hits += 1
            return _share(hits, len(eligible))
        return value

    this_week = _split(people, finished(set(week)))
    last_week = _split(people, finished(set(prev_week)))
    change = {key: (_share(this_week[key] - last_week[key], last_week[key]) if last_week[key] else None) for key in this_week}

    return [
        {"label": "Participants", "kind": "number", "values": _split(people, len),
         "note": "Accounts that signed up. The design is drawn at random at sign-up and never changes."},
        {"label": "Active today", "kind": "number", "values": _split(people, active_on([iso])),
         "note": "Accounts with at least one recorded action (page, tick, add…) today."},
        {"label": "Active in the last 7 days", "kind": "number", "values": _split(people, active_on(week)),
         "note": "Accounts with at least one recorded action in the 7 days up to today."},
        {"label": "Stickiness", "kind": "percent", "values": _split(people, stickiness),
         "note": "Average daily actives over the last 7 days ÷ weekly actives. 100% means every weekly user came every day."},
        {"label": "Tasks finished, all time", "kind": "number", "values": _split(people, lambda group: sum(p["completions"] for p in group)),
         "note": "Finished task-days due up to today. Unticking a task takes it back out."},
        {"label": "Tasks finished, last 7 days", "kind": "number", "values": this_week, "change": change,
         "note": "Ticks saved in the last 7 days, whatever day the task was due. The arrow compares with the 7 days before."},
        {"label": "Completion rate", "kind": "percent", "values": _split(people, completion),
         "note": "Finished ÷ due across every task-day up to today (a repeating task counts once per day it was due)."},
        {"label": "Average visit", "kind": "minutes", "values": _split(people, visit_minutes),
         "note": "Mean visit length. A visit ends after 30 minutes with no visible page, and is capped at 4 hours."},
        {"label": "Next-day return", "kind": "percent", "values": _split(people, came_back(1, True)),
         "note": "Share of accounts that came back the day after signing up (accounts at least 1 day old)."},
        {"label": "Week-later return", "kind": "percent", "values": _split(people, came_back(7, False)),
         "note": "Share that came back 7 or more days after signing up (accounts at least 7 days old)."},
    ]


# ---------- Charts ----------

CHART_W = 640
CHART_H = 210
PAD_LEFT = 40
PAD_RIGHT = 52
PAD_TOP = 12
PAD_BOTTOM = 24
SERIES_NAMES = {"plain": "Plain", "game": "Game"}


def _nice_max(value):
    """A round top for the y-axis, such as 5, 10, 25, or 100."""
    if value <= 0:
        return 1
    step = 10 ** math.floor(math.log10(value))
    for factor in (1, 2, 2.5, 5, 10):
        if value <= factor * step:
            return factor * step
    return 10 * step


def _axis(top, unit):
    span = CHART_H - PAD_TOP - PAD_BOTTOM
    ticks = []
    for index in range(5):
        value = top * index / 4
        label = f"{value:g}{'%' if unit == '%' else ''}"
        ticks.append({"y": round(CHART_H - PAD_BOTTOM - span * index / 4, 1), "label": label})
    return ticks


def _y(value, top):
    span = CHART_H - PAD_TOP - PAD_BOTTOM
    return round(CHART_H - PAD_BOTTOM - span * (value or 0) / top, 1)


def _line_chart(labels, titles, series, unit, top=None, every=5):
    """Geometry for an SVG line chart with one x per label and one line per design."""
    peak = max([value or 0 for values in series.values() for value in values] + [0])
    top = top or _nice_max(peak)
    width = CHART_W - PAD_LEFT - PAD_RIGHT
    gap = width / max(1, len(labels) - 1)
    xs = [round(PAD_LEFT + index * gap, 1) for index in range(len(labels))]
    lines = []
    for key, values in series.items():
        points = [{"x": xs[i], "y": _y(value, top), "value": value} for i, value in enumerate(values) if value is not None]
        path = " ".join(("M" if i == 0 else "L") + f"{point['x']},{point['y']}" for i, point in enumerate(points))
        lines.append({"key": key, "name": SERIES_NAMES[key], "path": path, "points": points,
                      "last": points[-1] if points else None})
    columns = []
    for i, label in enumerate(labels):
        parts = [f"{SERIES_NAMES[key]} {_fmt(series[key][i], unit)}" for key in series]
        columns.append({"x": xs[i], "left": round(xs[i] - gap / 2, 1), "width": round(gap, 1),
                        "label": label if i % every == 0 or i == len(labels) - 1 else "",
                        "tip": f"{titles[i]} · " + " · ".join(parts),
                        "values": {key: series[key][i] for key in series}, "title": titles[i],
                        "ys": {key: _y(series[key][i], top) for key in series if series[key][i] is not None}})
    # Name each line at its end. Two ends closer than 14px are pushed apart, upwards,
    # so the labels neither overlap nor fall onto the x-axis labels.
    ends = sorted((line for line in lines if line["last"]), key=lambda line: -line["last"]["y"])
    for index, line in enumerate(ends):
        line["label_y"] = min(line["last"]["y"] + 4, CHART_H - PAD_BOTTOM - 2)
        if index and ends[index - 1]["label_y"] - line["label_y"] < 14:
            line["label_y"] = ends[index - 1]["label_y"] - 14
    return {"w": CHART_W, "h": CHART_H, "left": PAD_LEFT, "right": CHART_W - PAD_RIGHT, "top": PAD_TOP,
            "base": CHART_H - PAD_BOTTOM, "ticks": _axis(top, unit), "lines": lines, "columns": columns, "unit": unit}


def _bar_chart(labels, titles, series, unit, top=None):
    """Geometry for grouped SVG bars: Plain then Game in each group, 2px apart."""
    peak = max([value or 0 for values in series.values() for value in values] + [0])
    top = top or _nice_max(peak)
    width = CHART_W - PAD_LEFT - PAD_RIGHT
    slot = width / len(labels)
    bar = max(2, min(18, (slot - 6) / len(series) - 2))
    groups = []
    for i, label in enumerate(labels):
        start = PAD_LEFT + slot * i + (slot - (bar + 2) * len(series) + 2) / 2
        bars = []
        for j, (key, values) in enumerate(series.items()):
            y = _y(values[i], top)
            bars.append({"key": key, "x": round(start + j * (bar + 2), 1), "y": y, "w": round(bar, 1),
                         "h": round(CHART_H - PAD_BOTTOM - y, 1)})
        parts = [f"{SERIES_NAMES[key]} {_fmt(series[key][i], unit)}" for key in series]
        groups.append({"x": round(PAD_LEFT + slot * i, 1), "w": round(slot, 1), "mid": round(PAD_LEFT + slot * (i + 0.5), 1),
                       "label": label, "bars": bars, "tip": f"{titles[i]} · " + " · ".join(parts),
                       "values": {key: series[key][i] for key in series}, "title": titles[i]})
    return {"w": CHART_W, "h": CHART_H, "left": PAD_LEFT, "right": CHART_W - PAD_RIGHT, "top": PAD_TOP,
            "base": CHART_H - PAD_BOTTOM, "ticks": _axis(top, unit), "groups": groups, "unit": unit}


def _fmt(value, unit):
    if value is None:
        return "—"
    if isinstance(value, float) and not value.is_integer():
        value = round(value, 2)
    elif isinstance(value, float):
        value = int(value)
    return f"{value}%" if unit == "%" else f"{value}"


def _charts(users, people, events, days_by_user, tasks_by_user, today):
    by_group = {group: [p for p in people if p["condition"] == group] for group in GROUPS}
    days = [today - timedelta(days=offset) for offset in range(CHART_DAYS - 1, -1, -1)]
    labels = [str(day.day) for day in days]
    titles = [day.strftime("%a %d %b") for day in days]

    # 1. Share of each design active per day.
    active = {}
    for group, members in by_group.items():
        values = []
        for day in days:
            iso = day.isoformat()
            joined = [p for p in members if p["signed_up"] <= iso]
            values.append(_share(sum(1 for p in joined if iso in p["visit_days"]), len(joined)) if joined else None)
        active[group] = values

    # 2. Accounts signed up so far.
    signups = {group: [sum(1 for p in members if p["signed_up"] <= day.isoformat()) for day in days]
               for group, members in by_group.items()}

    # 3. Retention curve: of the accounts old enough, the share seen N days after sign-up.
    curve_days = list(range(0, 15))
    curve = {}
    for group, members in by_group.items():
        values = []
        for gap in curve_days:
            eligible = [p for p in members if (today - gamification.as_date(p["signed_up"])).days >= gap]
            hits = sum(1 for p in eligible
                       if (gamification.as_date(p["signed_up"]) + timedelta(days=gap)).isoformat() in p["visit_days"])
            values.append(_share(hits, len(eligible)) if eligible else None)
        curve[group] = values

    # 4. When ticks happen: share of each design's ticks in each 3-hour block.
    condition_of = {user["id"]: user["condition"] for user in users}
    hours = {group: [0] * 8 for group in GROUPS}
    for user_id, rows in days_by_user.items():
        for row in rows:
            if row["status"] == "done" and row["completed_at"] and condition_of.get(user_id) in hours:
                hours[condition_of[user_id]][int(str(row["completed_at"])[11:13] or 0) // 3] += 1
    hour_share = {group: [_share(count, sum(counts)) or 0 for count in counts] for group, counts in hours.items()}
    blocks = [f"{start:02d}–{start + 3:02d}" for start in range(0, 24, 3)]

    # 5. Completion rate by weekday (due task-days up to today).
    week_due = {group: [0] * 7 for group in GROUPS}
    week_done = {group: [0] * 7 for group in GROUPS}
    start = today - timedelta(days=MAX_HISTORY_DAYS)
    for user in users:
        group = user["condition"]
        tasks = tasks_by_user.get(user["id"], [])
        if not tasks:
            continue
        done_keys = {(row["task_id"], row["day"]) for row in days_by_user.get(user["id"], []) if row["status"] == "done"}
        first = max(start, min(gamification.as_date(task["due_date"]) for task in tasks))
        day = first
        while day <= today:
            for task in tasks:
                if gamification.occurs_on(task, day):
                    week_due[group][day.weekday()] += 1
                    if (task["id"], day.isoformat()) in done_keys:
                        week_done[group][day.weekday()] += 1
            day += timedelta(days=1)
    weekday_rate = {group: [_share(week_done[group][i], week_due[group][i]) for i in range(7)] for group in GROUPS}
    weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    return [
        {"id": "active", "title": "Daily active share", "kind": "line",
         "note": "Each day: accounts with any recorded action ÷ accounts on that design that had joined by then.",
         "chart": _line_chart(labels, titles, active, "%", top=100)},
        {"id": "retention", "title": "Retention curve", "kind": "line",
         "note": "Day N after sign-up: share of accounts at least N days old that came back on exactly that day.",
         "chart": _line_chart([f"D{gap}" for gap in curve_days], [f"Day {gap} after sign-up" for gap in curve_days],
                              curve, "%", top=100, every=2)},
        {"id": "signups", "title": "Accounts over time", "kind": "line",
         "note": "Running total of sign-ups on each design. An even split keeps the comparison fair.",
         "chart": _line_chart(labels, titles, signups, "")},
        {"id": "hours", "title": "When tasks get ticked", "kind": "bar",
         "note": "Share of each design's ticks in each 3-hour block of the day (study time zone).",
         "chart": _bar_chart(blocks, [f"{block}h" for block in blocks], hour_share, "%")},
        {"id": "weekday", "title": "Completion rate by weekday", "kind": "bar",
         "note": "Finished ÷ due task-days that fell on each weekday, all history up to today.",
         "chart": _bar_chart(weekdays, weekdays, weekday_rate, "%", top=100)},
    ]


# ---------- Game economy ----------


def _economy(users, events, today):
    """Coins, crates, quests, badges, and drops. Only the game design has these."""
    game_ids = {user["id"] for user in users if user["condition"] == "game"}
    game_events = [event for event in events if event["user_id"] in game_ids]

    def meta(event):
        try:
            return json.loads(event["metadata"] or "{}")
        except ValueError:
            return {}

    earned_tasks = sum(int(meta(e).get("coins", 0)) for e in game_events if e["event_type"] == "task_completed")
    earned_quests = sum(int(meta(e).get("coins", 0)) for e in game_events if e["event_type"] == "quest_completed")
    spent = sum(int(meta(e).get("cost", 0)) for e in game_events if e["event_type"] in ("currency_spent", "drop_claimed"))

    crates = {}
    for event in game_events:
        if event["event_type"] == "box_opened":
            info = meta(event)
            crate = "Showcase crate" if info.get("crate") == cosmetics.SHOWCASE["key"] else "Mystery box"
            crates.setdefault(crate, {"common": 0, "rare": 0, "epic": 0, "legendary": 0, "total": 0})
            crates[crate][info.get("rarity", "common")] = crates[crate].get(info.get("rarity", "common"), 0) + 1
            crates[crate]["total"] += 1

    picks = [row for row in database.all_quest_picks() if row["user_id"] in game_ids and row["day"] <= today.isoformat()]
    claims = [row for row in database.all_quest_claims() if row["user_id"] in game_ids]
    daily_claims = [row for row in claims if row["quest_key"] in quests.BY_KEY]
    by_difficulty = []
    for slot in quests.SLOTS:
        offered = [row for row in picks if row["slot"] == slot]
        keys = {(row["user_id"], row["day"], row["quest_key"]) for row in offered}
        done = sum(1 for row in daily_claims if (row["user_id"], row["day"], row["quest_key"]) in keys)
        by_difficulty.append({"name": quests.DIFFICULTY[slot]["name"], "offered": len(offered), "done": done,
                              "rate": _share(done, len(offered))})
    popular = {}
    for row in claims:
        popular[row["quest_key"]] = popular.get(row["quest_key"], 0) + 1
    top_quests = sorted(popular.items(), key=lambda item: -item[1])[:8]

    badge_counts = {}
    for row in database.all_badges():
        if row["user_id"] in game_ids:
            badge_counts[row["badge_key"]] = badge_counts.get(row["badge_key"], 0) + 1
    badges = []
    for badge in gamification.BADGES:
        count = badge_counts.get(badge["key"], 0)
        badges.append({"name": badge["name"], "emoji": badge["emoji"], "group": badge["group"], "count": count,
                       "share": _share(count, len(game_ids))})
    badges.sort(key=lambda row: -row["count"])

    holders = {}
    for row in database.collectible_claims():
        holders.setdefault(row["item_key"], []).append(row)
    drops = []
    for entry in cosmetics.ALL_CARDS:
        if entry["unlock"] == "drop":
            taken = holders.get(entry["key"], [])
            drops.append({"name": entry["name"], "kind": entry["kind"], "rarity": entry["rarity"], "supply": entry["value"],
                          "claimed": len(taken), "holders": [f"#{row['serial']} {row['username']}" for row in taken]})

    return {
        "earned_tasks": earned_tasks,
        "earned_quests": earned_quests,
        "spent": spent,
        "crates": crates,
        "quests": by_difficulty,
        "top_quests": [{"name": quests.quest_name(key), "count": count} for key, count in top_quests],
        "badges": badges,
        "drops": drops,
        "players": len(game_ids),
    }


def quest_admin():
    """Event quests for the admin: what is on today, what is coming, and what has ended."""
    today = config.today().isoformat()
    claims = {}
    for claim in database.all_quest_claims():
        if claim["quest_key"].startswith("custom_"):
            claims.setdefault(claim["quest_key"], []).append(claim)
    players = sum(1 for user in database.all_users() if user["condition"] == "game")
    rows = []
    for row in database.all_custom_quests():
        state = "upcoming" if row["start_day"] > today else ("ended" if row["end_day"] < today else "live")
        description, unit = quests.METRICS.get(row["metric"], ("Unknown measure", ""))
        taken = claims.get(f"custom_{row['id']}", [])
        finishers = len({claim["user_id"] for claim in taken})
        rows.append(dict(row, state=state, measure=description, unit=unit, completions=len(taken),
                         finishers=finishers, reach=_share(finishers, players) or 0))
    return {
        "rows": rows,
        "players": players,
        "catalogue": len(quests.CATALOGUE),
        "slots": [{"name": quests.DIFFICULTY[slot]["name"], "reward": quests.DIFFICULTY[slot]["reward"],
                   "count": sum(1 for quest in quests.CATALOGUE if quest["difficulty"] == slot)} for slot in quests.SLOTS],
    }


# ---------- CSV files ----------

PEOPLE_COLUMNS = [
    "username", "condition", "signed_up", "tasks_created", "completions",
    "active_days", "streak_current",
    "streak_max", "completion_rate", "sessions", "avg_session_minutes",
    "total_minutes", "days_visited", "returned", "active_week", "interactions",
    "reminders_set", "repeating_tasks", "last_seen",
]


def people_csv(report):
    """One row per account, ready to open in Excel or Google Sheets."""
    rows = [[_blank(person[column]) for column in PEOPLE_COLUMNS] for person in report["people"]]
    return _csv(PEOPLE_COLUMNS, rows)


def events_csv():
    """Every recorded action, one row at a time."""
    rows = [
        [event["created_at"], event["username"], event["condition"], event["event_type"], event["metadata"]]
        for event in database.all_events()
    ]
    return _csv(["time", "username", "condition", "event_type", "details"], rows)


# ---------- Small helpers ----------


def _session_seconds(row):
    start = datetime.fromisoformat(row["started_at"])
    end = datetime.fromisoformat(row["ended_at"] or row["last_seen_at"] or row["started_at"])
    seconds = int((end - start).total_seconds())
    return min(max(seconds, 0), MAX_SESSION_SECONDS)


def _group(rows, key):
    grouped = {}
    for row in rows:
        grouped.setdefault(row[key], []).append(row)
    return grouped


def _mean(values):
    numbers = [value for value in values if value is not None]
    if not numbers:
        return None
    return round(sum(numbers) / len(numbers), 1)


def _median(values):
    numbers = [value for value in values if value is not None]
    if not numbers:
        return None
    return round(statistics.median(numbers), 1)


def _blank(value):
    return "" if value is None else value


def _safe_cell(value):
    # Stops a name that begins with = from becoming a formula in Excel.
    text = "" if value is None else str(value)
    if text[:1] in "=+-@":
        return "'" + text
    return text


def _csv(headers, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows([[_safe_cell(cell) for cell in row] for row in rows])
    return buffer.getvalue()
