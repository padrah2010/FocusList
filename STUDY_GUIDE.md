# How to compare the two designs

This guide is for the write-up. It explains what the website is testing, what each number means, and how to get the numbers out.

## The question

Do people finish more of their tasks, come back more consistently, and interact more when the to-do list is gamified?

There are two ideas you can state before looking at the results:

1. The game design will show higher consistency. That means more active days and longer streaks.
2. The game design may change how much of the list gets finished, in either direction. Finishing might feel more rewarding, or the extra panels might take attention. Compare the share of due tasks finished and then say which one happened.

Visits, visit length, and recorded actions are extra evidence about engagement. They are not the same thing as finishing more work.

## What stays the same

Both designs can:

- Add, edit, delete, and clear tasks
- Mark one task done, or mark every task on that day
- Show a calendar and tasks on future dates
- Repeat a task every day, every weekday, every week, or every month
- Store a reminder and show it when that time has passed
- Sign up and log in with any email address, proven with a 6-digit emailed code or with Google
- A profile page with name and password settings, and password resets by emailed code
- Show one-day tasks from the last two weeks that were not finished, with a "Move to today" button
- Week strip, quick add box, keyboard shortcuts on every page, and pages that update without reloading

The plain design also has a light / dark switch. The game design has its own dark look and colour themes instead.

A streak is stored for both designs. A day counts when at least one task is finished. The plain design does not show the streak. Hiding it is part of the comparison. The results page can still read it.

## What only the game design adds

- XP for today is the percent of today's tasks that are finished. Two out of four is 50 XP. The whole list is 100 XP. Unchecking a task lowers today's XP.
- Past days are saved, and re-scored on every visit. Ticking a task on an earlier day still changes that day's XP. The level bar adds the saved days to today.
- Level 1 needs 100 XP to reach level 2. Level 2 needs 200 more. Level 3 needs 300 more. The cost is 100 times the current level.
- Titles: Starter at levels 1 and 2, Organiser at 3, Achiever at 5, Champion at 8, Legend at 12. Players can show a collected title on their banner instead.
- 10 coins for a finished task. Daily quests pay 15 (easy), 25 (medium), or 40 (hard). The avatar's gear adds to both.
- Quests: each person gets three a day (one easy, one medium, one hard), picked at random from 106 and saved when they first open the site that day. Quests that could no longer be finished, or that would be finished the moment they appear, are skipped. The admin can add event quests that everyone sees on chosen days.
- Gear: the drawn character wears one item in each of seven slots (hat, face, outfit, back, held item, pet, aura). Skins (body colours) unlock by level. Each item has a rarity (common, rare, epic, legendary) and pays extra coins per task or per quest. Some items unlock at a higher level.
- Mystery box: 75 coins for a random item. Chances are shown in the shop (55% common, 30% rare, 12% epic, 3% legendary). Legendary items only come from a box. A duplicate gives 35 coins back.
- Power-ups: streak freeze (covers one missed day), Double XP (today's XP counts twice), and Coin rush (today's tasks pay double coins).
- Themes: colour schemes for the game pages, bought with coins.
- Leaderboard: game players ranked by XP this week or of all time, each shown on their own profile banner. A trophy tab previews a second leaderboard that is not live yet: eight leagues from Bronze to Legend, each with its own emblem, and a one-of-a-kind First Legend badge for the first player to reach Legend League.
- Badges: 45 that can be earned now, in eight groups (getting started, streaks, tasks finished, perfect days, habits, levels, quests, collection), plus First Legend, which waits for the trophy season. Count badges show progress, such as 37 / 50 tasks. Up to three can be pinned on the banner.
- Banners and collection: a banner is a wallpaper, a title, and pinned badges. Wallpapers and titles are trading cards with a rarity, unlocked by level, badge, coins, the showcase crate, or a limited drop. A limited drop has a fixed number of numbered copies for the whole site.
- Calendar days show 1 to 5 stars from that day's completion percent (1–20% is one star, 81–100% is five). Today's stars update live. Future days have none.
- The report page is a personal week, month, or year summary. It is not the comparison of the two designs.

## How people are assigned

Sign-up picks `plain` or `game` at random and saves it on the account. The screens never say "you are in group A". Someone on the game design can tell it is playful. Someone on the plain design just sees a list. They are not offered a switch, because letting people choose would mix up the result.

The consent line on the sign-up form tells them that use of the list is saved for a school comparison.

## Open the results

1. Start the site.
2. Go to `/admin` on the address printed when you started the site. That is normally [http://127.0.0.1:5000/admin](http://127.0.0.1:5000/admin). The old `/research` address still works.
3. Enter the admin password. The starting password in `config.py` is `study-admin` until you change it.
4. Read the comparison table first. Then the funnel and the 30-day charts, then each person.

There is no link to this page from the to-do list.

If one design has fewer than 3 people, the page says so. With a friends-and-family sample, say that the result is a clue rather than proof.

Accounts you made only to test buttons will affect the averages. Delete them with the **Delete** button on the dashboard before real people join. Do not delete real participants or the whole database after the study has started.

## What each measure means

**Effect size (d).** The gap between the two averages, measured in standard deviations. About 0.2 is small, 0.5 medium, 0.8 large. A positive d means the game design is higher. Quote it next to the averages. It needs at least 2 people on each side.

**Average active days.** How many different dates a person finished at least one task, averaged across people in that design.

**Average current streak and average best streak.** A streak grows on calendar days with at least one finished task. Today does not wipe the streak if today's list is still unfinished. A bought streak freeze can fill a recent missed day. The best streak is the longest chain. These are the consistency numbers.

**Average share of due tasks finished.** For each person, finished task-slots divided by task-slots that were due, looking back at most one year. People with no tasks are left out of this average. The page uses each person's percentage, then averages those percentages.

**Average visits and average visit length.** A visit starts at login, or when someone comes back after 30 minutes or more away (the login cookie lasts 30 days, so most returns do not need a new login). The visit clock only moves while the page is on screen, not while it sits in a background tab. Length runs until logout or the last moment the page was seen, and it is capped at 4 hours. Visits recorded before this rule was added only counted logins. A longer visit can mean the person spent time on the rewards, not that they got more done. Keep this separate from the consistency numbers.

**Average recorded actions.** Everything saved in the event log, including page opens. The second table splits that by action name. Useful names are `task_created`, `task_completed`, `task_rescheduled`, `page_view`, `shortcut_used`, `reminder_dismissed`, `quest_completed`, `badge_earned`, `box_opened`, `item_worn`, and `currency_spent`. Older rows may include `timer_started` and `timer_stopped` from the stopwatch that was removed.

**Retention.** "Came back on a later day" is the share of people with any recorded action after their sign-up day. "Visited in the last 7 days" is the share seen this week. The funnel shows how many got from signing up, to adding a task, to finishing one, to coming back, to finishing tasks on 3 or more days.

**Game features used.** Counts of shop, box, gear, theme, and leaderboard use. Plain has none of these, so they describe the game group only. The details column in the actions CSV says which page was opened.

## Download the spreadsheets

On the results page:

- **Download people CSV** is one row per account. Use this for the averages.
- **Download every action CSV** is one row per click or save. Use this if you want to count a single kind of interaction.

Open either file in Excel or Google Sheets.

The people file columns are:

`username`, `condition`, `signed_up`, `tasks_created`, `completions`, `active_days`, `streak_current`, `streak_max`, `completion_rate`, `sessions`, `avg_session_minutes`, `total_minutes`, `days_visited`, `returned`, `active_week`, `interactions`, `reminders_set`, `repeating_tasks`, `last_seen`

In Excel, if those headers are row 1 and the data starts at row 2, these formulas give the game design's average active days and the plain design's average active days:

```text
=AVERAGEIF(B:B,"game",F:F)
=AVERAGEIF(B:B,"plain",F:F)
```

Column B is the design. Column F is active days. Change `F` to another column to average that measure. Column I is the share of due tasks finished. For a significance test, Excel's `=T.TEST(range_plain, range_game, 2, 3)` gives a p-value (Welch's test). Below 0.05 is the usual line, but a small sample rarely gets there, so report the effect size as well.

## A shape for the write-up

1. State the question and the two designs. Say that the task tools match and the rewards are the difference.
2. Say how many people were in each design.
3. Report the share of due tasks finished for both designs, with the effect size. Say which design finished more.
4. Report active days, current streak, and best streak. Say which design was more consistent.
5. Report visits, visit length, actions, and retention as engagement. If the game design has longer visits but a similar share of tasks finished, say that directly. Longer time on the site is not more work done.
6. Mention the limits below.
7. Answer the question in two or three sentences. Match the claim to the numbers you actually have.

## Limits to mention

- Friends and family are a small group. A few very active people can move an average.
- Anyone with an email can join, so people are not a random sample of any one group.
- The game design has more screens, so more actions do not always mean more tasks were finished.
- The leaderboard lets game players compare themselves with each other, which plain players cannot do. That is part of the game design being tested.
- Anyone can see that one version is playful. The study does not hide that. It only hides which research label they were given.
- Reminder pop-ups depend on the browser. The in-page reminder is the reliable one. Phones, especially iPhones, may block browser notifications.
- "Today" follows the timezone in `config.py`. If the server clock and a participant's clock disagree, a reminder can appear early or late. The saved timestamps all use the study timezone.
- Results describe this group. They do not prove that every gamified website works this way.

## If a number looks wrong

- One design has almost everyone: random assignment can be uneven in a small group. Report the counts. Do not move people from one design to the other.
- A streak fell: undoing the only finished task on a day removes that day from the chain. A missed day with no freeze does the same.
- XP in the database looks lower than the level bar: today's XP is calculated live and is written into the saved total after the day ends. Earlier days are re-scored on each visit, so ticking a past task late still counts.
