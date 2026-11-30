"""Game design only: profile banners, titles, collectible cards, limited
drops, the showcase crate, the crate reel, and the trophy leagues.

Every collectible has a rarity and one way to unlock it:

    free            everyone has it
    level  n        reach level n
    badge  key      earn that badge
    shop   cost     buy it with coins
    crate           win it from the showcase crate
    drop   supply   a limited drop: only `supply` copies exist on the whole
                    site, first come first served. Once they are gone the
                    card shows who holds each numbered copy.
    soon            a teaser for the "New drops" shelf. Not obtainable yet.

Banners are drawn in CSS (game.css, .banner-<key>), so there are no image
files to host.
"""

import random

# Rarity order, lowest first. Mythic is only used for limited drops.
CARD_RARITIES = {
    "common": {"name": "Common", "mark": "●", "rank": 1},
    "rare": {"name": "Rare", "mark": "◆", "rank": 2},
    "epic": {"name": "Epic", "mark": "★", "rank": 3},
    "legendary": {"name": "Legendary", "mark": "★★", "rank": 4},
    "mythic": {"name": "Mythic", "mark": "✦", "rank": 5},
}


def _card(key, name, rarity, unlock, value=None, flavour=""):
    return {"key": key, "name": name, "rarity": rarity, "unlock": unlock, "value": value, "flavour": flavour}


DEFAULT_BANNER = "starlight"

BANNERS = [
    _card("starlight", "Starlight", "common", "free", flavour="Every journey starts under the same sky."),
    _card("sunrise", "Sunrise", "common", "free", flavour="A fresh list, a fresh start."),
    _card("mint", "Mint wave", "common", "level", 2, "Cool, calm, collected."),
    _card("ocean", "Deep ocean", "rare", "level", 3, "Still waters, long streaks."),
    _card("ember", "Ember", "rare", "badge", "streak_7", "A week of fire."),
    _card("sakura", "Sakura", "rare", "shop", 150, "Petals for the patient."),
    _card("aurora", "Aurora", "epic", "level", 5, "Lights that only show to the steady."),
    _card("circuit", "Circuit", "epic", "badge", "tasks_100", "One hundred ticks, wired in."),
    _card("retro", "Retro grid", "epic", "shop", 250, "Drive into the sunset of your list."),
    _card("nebula", "Nebula", "rare", "crate", flavour="Swirls of unfinished business."),
    _card("lava", "Lava lamp", "epic", "crate", flavour="Slow, warm, hypnotic."),
    _card("golden", "Golden hour", "legendary", "crate", flavour="The best light comes once a day."),
    _card("prism", "Prism", "legendary", "crate", flavour="Every colour of a perfect week."),
    _card("phoenix", "Phoenix", "legendary", "drop", 5, "Rises from every broken streak."),
    _card("eclipse", "Eclipse", "mythic", "drop", 2, "Only two exist. Ever."),
    _card("crown_jewels", "Crown jewels", "mythic", "drop", 2, "Royalty, numbered."),
    _card("glacier", "Glacier", "mythic", "soon", flavour="Frozen in time. Thawing soon."),
    _card("thunder", "Thunderstrike", "legendary", "soon", flavour="Coming with the next storm."),
]

TITLES = [
    _card("t_planner", "The Planner", "common", "badge", "planner"),
    _card("t_early", "Early Bird", "rare", "badge", "early_bird"),
    _card("t_owl", "Night Owl", "rare", "badge", "night_owl"),
    _card("t_weekend", "Weekend Warrior", "rare", "badge", "weekend_warrior"),
    _card("t_speed", "Speedrunner", "epic", "badge", "speed_run"),
    _card("t_slayer", "Task Slayer", "epic", "badge", "tasks_100"),
    _card("t_unstoppable", "Unstoppable", "epic", "badge", "streak_30"),
    _card("t_perfect", "Perfectionist", "epic", "badge", "perfect_25"),
    _card("t_quests", "Quest Hunter", "epic", "badge", "quests_50"),
    _card("t_collector", "Collector", "epic", "badge", "collector_15"),
    _card("t_roller", "High Roller", "legendary", "badge", "big_spender"),
    _card("t_lucky", "Lucky Charm", "legendary", "badge", "lucky"),
    _card("t_hustler", "Hustler", "rare", "shop", 100),
    _card("t_gremlin", "Focus Gremlin", "rare", "crate"),
    _card("t_chaos", "Chaos Organiser", "rare", "crate"),
    _card("t_main", "Main Character", "epic", "crate"),
    _card("t_wizard", "Productivity Wizard", "legendary", "crate"),
    _card("t_legend", "Certified Legend", "legendary", "crate"),
    _card("t_chosen", "The Chosen One", "mythic", "drop", 2),
    _card("t_og", "Original", "mythic", "drop", 3),
    _card("t_mystery", "???", "mythic", "soon"),
]

# Skins sold only as limited drops. The colours are added to
# gamification.SKINS so the avatar can be drawn wearing them.
DROP_SKINS = [
    _card("holo", "Holo", "mythic", "drop", 2, "Shifts colour with every step."),
    _card("ruby", "Ruby", "legendary", "drop", 4, "Cut from a perfect month."),
    _card("void", "Void", "mythic", "soon", flavour="Something dark is coming."),
]

# Coins for a limited drop, by rarity.
DROP_COST = {"legendary": 900, "mythic": 1500}

SHOWCASE = {"key": "showcase_crate", "name": "Showcase crate", "emoji": "💼", "cost": 120}
SHOWCASE_WEIGHTS = {"rare": 64, "epic": 28, "legendary": 8}
SHOWCASE_REFUND = 50

# Each card has a number in the full set, like a trading card.
ALL_CARDS = (
    [dict(card, kind="banner") for card in BANNERS]
    + [dict(card, kind="title") for card in TITLES]
    + [dict(card, kind="skin") for card in DROP_SKINS]
)
for _number, _entry in enumerate(ALL_CARDS, start=1):
    _entry["number"] = _number
CARD_COUNT = len(ALL_CARDS)


def card(key):
    for entry in ALL_CARDS:
        if entry["key"] == key:
            return entry
    return None


def banner(key):
    found = card(key)
    if found and found["kind"] == "banner":
        return found
    return card(DEFAULT_BANNER)


def title(key):
    found = card(key)
    return found if found and found["kind"] == "title" else None


def drop_cost(entry):
    return DROP_COST.get(entry["rarity"], 900)


def unlock_text(entry):
    """One line telling the player how to get this card."""
    unlock, value = entry["unlock"], entry["value"]
    if unlock == "free":
        return "Free for everyone"
    if unlock == "level":
        return f"Reach level {value}"
    if unlock == "badge":
        from gamification import badge_info  # Avoids a circular import at load time.
        info = badge_info(value)
        return f"Earn the {info['name']} badge" if info else "Earn a badge"
    if unlock == "shop":
        return f"{value} 🪙 in the collection"
    if unlock == "crate":
        return "Showcase crate"
    if unlock == "drop":
        return f"Limited drop · only {value} exist"
    return "New drop · coming soon"


def has_card(entry, user, badges_owned, claims):
    """True when this person may use the card."""
    unlock, value = entry["unlock"], entry["value"]
    if unlock == "free":
        return True
    if unlock == "level":
        return int(user["level"] or 1) >= value
    if unlock == "badge":
        return value in badges_owned
    if unlock == "drop":
        return entry["key"] in claims
    if unlock == "soon":
        return False
    return entry["key"] in (user["owned_items"] or "").split(",")


# ---------- Showcase crate and the crate reel ----------


def showcase_pool():
    return [entry for entry in ALL_CARDS if entry["unlock"] == "crate"]


def roll_showcase():
    names = list(SHOWCASE_WEIGHTS)
    rarity = random.choices(names, weights=[SHOWCASE_WEIGHTS[name] for name in names])[0]
    return random.choice([entry for entry in showcase_pool() if entry["rarity"] == rarity])


REEL_LENGTH = 52
REEL_WIN = 44


def build_reel(winner, pool, weights):
    """The strip of prizes that spins past the marker, like a case opening.

    Filler tiles are drawn by the same odds as the real roll, so the strip
    looks honest. The prize sits at REEL_WIN. When the prize is not
    legendary, a legendary is placed right next to it so it slides just
    past the marker: the near miss is part of the show, not the odds.
    """
    by_rarity = {}
    for entry in pool:
        by_rarity.setdefault(entry["rarity"], []).append(entry)
    names = [name for name in weights if name in by_rarity]
    tiles = []
    for _ in range(REEL_LENGTH):
        rarity = random.choices(names, weights=[weights[name] for name in names])[0]
        tiles.append(random.choice(by_rarity[rarity]))
    # A couple of legendaries flash by early so the player sees what is possible.
    legendaries = by_rarity.get("legendary", [])
    if legendaries:
        for spot in random.sample(range(8, REEL_WIN - 6), 2):
            tiles[spot] = random.choice(legendaries)
        if winner["rarity"] != "legendary":
            tiles[REEL_WIN + 1] = random.choice(legendaries)
    tiles[REEL_WIN] = winner
    return [_tile(entry) for entry in tiles]


def _tile(entry):
    return {
        "key": entry["key"],
        "name": entry["name"],
        "rarity": entry["rarity"],
        "emoji": entry.get("emoji", ""),
        "kind": entry.get("kind", "gear"),
    }


# ---------- Trophy leagues (coming soon) ----------

# The trophy count where each league starts. Lower is better than none:
# under 400 trophies a player is Unranked.
LEAGUES = [
    ("Bronze", "bronze", [("III", 400), ("II", 500), ("I", 600)]),
    ("Silver", "silver", [("III", 800), ("II", 1000), ("I", 1200)]),
    ("Gold", "gold", [("III", 1400), ("II", 1600), ("I", 1800)]),
    ("Crystal", "crystal", [("III", 2000), ("II", 2200), ("I", 2400)]),
    ("Master", "master", [("III", 2600), ("II", 2800), ("I", 3000)]),
    ("Champion", "champion", [("III", 3200), ("II", 3500), ("I", 3800)]),
    ("Titan", "titan", [("III", 4100), ("II", 4400), ("I", 4700)]),
    ("Legend", "legend", [("", 5000)]),
]

# How trophies are planned to work once the season opens.
TROPHY_RULES = [
    ("🏆", "+30", "Clear every task due on a day"),
    ("✅", "+15", "Finish at least half of a day's list"),
    ("🎯", "+10", "Finish all of your daily quests"),
    ("🔥", "+5", "Each day your streak continues"),
    ("💔", "−20", "A day with tasks due and none finished"),
]


def league_ladder():
    """Every league tier, highest first, with the trophies needed to enter it."""
    ladder = []
    for name, key, tiers in LEAGUES:
        for count, (roman, start) in enumerate(tiers):
            ladder.append({
                "name": f"{name} {roman}".strip(),
                "family": name,
                "key": key,
                # Pips under the shield: III has one, I (the top of the league) has three.
                "tier": count + 1 if roman else 0,
                "start": start,
            })
    ladder.reverse()
    return ladder


# Planned coins at the end of a season, and one line about each league.
LEAGUE_INFO = {
    "bronze": (50, "Where every climb starts. One good day is enough to get here."),
    "silver": (100, "A steady week of finished lists keeps you here."),
    "gold": (200, "Most days cleared, most quests done. Missed days start to hurt."),
    "crystal": (350, "Streaks matter now. A day with nothing done costs real ground."),
    "master": (500, "Only players who rarely miss a day hold on to Master."),
    "champion": (750, "Weeks of cleared lists and finished quests, back to back."),
    "titan": (1000, "The last step before Legend. Every day counts."),
    "legend": (1500, "The top of the road. One league, no divisions, and a badge only the first player ever gets."),
}


def league_families():
    """One entry per league, lowest first, with its divisions (III, II, I) and their trophy ranges."""
    starts = [start for _, _, tiers in LEAGUES for _, start in tiers]
    families = []
    index = 0
    for name, key, tiers in LEAGUES:
        divisions = []
        for count, (roman, start) in enumerate(tiers):
            index += 1
            end = starts[index] - 1 if index < len(starts) else None
            divisions.append({"name": f"{name} {roman}".strip(), "roman": roman, "key": key,
                              "tier": count + 1 if roman else 0, "start": start, "end": end})
        reward, blurb = LEAGUE_INFO[key]
        families.append({"name": name, "key": key, "start": tiers[0][1], "tier": 0,
                         "divisions": divisions, "reward": reward, "blurb": blurb})
    return families


def league_for(trophies):
    for tier in league_ladder():
        if trophies >= tier["start"]:
            return tier
    return {"name": "Unranked", "family": "Unranked", "key": "unranked", "tier": 0, "start": 0}
