# FocusList

FocusList is a to-do website built for a school study: **does a gamified to-do list help people finish more of their tasks and come back more often?**

There is one website with two locked designs:

| Design | What people see |
| --- | --- |
| **Plain** | A clean to-do list with a light / dark switch. No points, badges, or shop. |
| **Game** | The same list, plus XP and levels, coins, daily quests, badges, an avatar with gear, a shop with crates and power-ups, colour themes, profile banners, a trading-card collection, a trophy leaderboard, and a personal report. |

Anyone with an email address can join. They prove the address is theirs with a 6-digit code sent to it, or by signing in with Google.

Each new account gets one design at random and cannot switch, so the comparison stays fair. The person running the study opens `/admin` to compare the two groups.

## Quick start

You need Python 3.10 or newer.

```powershell
python -m pip install -r requirements.txt
python app.py
```

Then open [http://127.0.0.1:5000](http://127.0.0.1:5000). Sign-up codes are always sent by real email, so first copy `.env.example` to `.env` and fill in a Gmail address and App Password (see [HOW_TO_RUN.md](HOW_TO_RUN.md), step 3b). The admin dashboard is at `/admin` and the starting password is `study-admin`.

New to this? Follow **[HOW_TO_RUN.md](HOW_TO_RUN.md)**, which goes one step at a time.

## Documents in this project

| File | Read it when you want to |
| --- | --- |
| [HOW_TO_RUN.md](HOW_TO_RUN.md) | Run the site on your own laptop, step by step |
| [DEPLOY_SIMPLE.md](DEPLOY_SIMPLE.md) | Put the site online with Supabase and Vercel, step by step |
| [DEPLOY.md](DEPLOY.md) | Put the site online, with every detail and option |
| [STUDY_GUIDE.md](STUDY_GUIDE.md) | Understand the numbers and write the comparison |

## Features

**Accounts**

- Sign up with any email address. A 6-digit code is emailed to prove the address (it works for 10 minutes and allows 5 tries)
- **Continue with Google** (shown only when Google is set up)
- Log in with email and password, or with Google
- Forgot password: a new code is emailed, then you choose a new password
- Change the name other players see at any time on the profile. This works for Google accounts too; they only type a password if they have set one
- Other players only ever see the chosen name, never the email

**Both designs**

- Add, edit, delete, and clear tasks, with notes, a date, a reminder time, and repeats (daily, weekdays, weekly, monthly)
- Calendar, week strip, quick-add box, and keyboard shortcuts (press `?` on any page)
- Unfinished tasks from the last two weeks, with a "Move to today" button

**Game design only**

- XP from the share of today's tasks finished, levels, and titles
- Coins, three daily quests (easy, medium, hard), and event quests set by the admin
- Badges, an avatar with gear, a shop, crates, power-ups, colour themes, and banners
- A trading-card collection with limited drops, a trophy leaderboard with leagues, and a personal report

**Admin dashboard (`/admin`)**

- Overview, charts, a side-by-side comparison of the two designs, the game economy, event quests, and a people table with each person's email
- CSV downloads for Excel or Google Sheets
- Reset a tester's password, delete test accounts, or reset all study data (a backup is saved first)

## Settings

Put these in a `.env` file in the project folder (copy `.env.example`), set them as environment variables, or change the defaults in `config.py`:

| Name | What it does | Default |
| --- | --- | --- |
| `ADMIN_PASSWORD` | Opens `/admin` | `study-admin` |
| `SECRET_KEY` | Protects login cookies. Use a long random value online | `dev-only-change-me` |
| `TIMEZONE` | Decides what "today" means | `Asia/Kolkata` |
| `SECURE_COOKIES` | Set to `1` online so cookies only travel over https | off |
| `DATABASE` | Where the database file lives | `instance/study.db` |
| `DATABASE_URL` | An online PostgreSQL database, such as Supabase's **Transaction pooler** connection string. When set, it is used instead of the file | empty, so the file is used |
| `MAIL_SERVER`, `MAIL_PORT` | The mail server that sends codes, for example `smtp.gmail.com` and `587` | empty, so email sign-up is switched off |
| `MAIL_USERNAME`, `MAIL_PASSWORD` | The sending mail account. For Gmail, use an App Password | empty |
| `MAIL_FROM` | The sender address shown in the email | same as `MAIL_USERNAME` |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Turn on **Continue with Google** (from Google Cloud Console) | empty, so the button is hidden |

The online version refuses to start until `SECRET_KEY` and `ADMIN_PASSWORD` are changed and the `MAIL_` settings are filled in. On Vercel it also needs `DATABASE_URL`. [DEPLOY_SIMPLE.md](DEPLOY_SIMPLE.md) shows how to get each value.

## How it is built

- **Backend:** Python and [Flask](https://flask.palletsprojects.com/)
- **Database:** on a laptop, SQLite, a single file at `instance/study.db`. Online, PostgreSQL on [Supabase](https://supabase.com) when `DATABASE_URL` is set. Either way the tables are created on first start, and starting the app also adds any new columns to an older database.
- **Hosting:** [Vercel](https://vercel.com) runs `app.py` directly and serves the `public/` folder. PythonAnywhere with the SQLite file also works ([DEPLOY.md](DEPLOY.md)).
- **Frontend:** Jinja templates, plain CSS, and plain JavaScript. No build step.

| File | Job |
| --- | --- |
| `app.py` | Pages, sign-up, login, emailed codes, Google sign-in, and every form |
| `mailer.py` | Emails the 6-digit codes through the SMTP mail account |
| `google_login.py` | Talks to Google for **Continue with Google** |
| `database.py` | Opens SQLite or PostgreSQL (Supabase), adds new columns, saves emailed codes, and resets study data |
| `gamification.py` | Repeats, streaks, XP, coins, badges, gear, crates, boosts, themes, leaderboard, reports |
| `quests.py` | The 106 daily quests and the daily pick |
| `cosmetics.py` | Banners, titles, trading cards, limited drops, the crate reel, trophy leagues |
| `analytics.py` | Turns saved rows into the admin dashboard and CSV files |
| `schema.sql` | Table definitions |
| `config.py` | Passwords, secret key, timezone, database path, mail and Google settings. Reads `.env` if there is one |
| `.env.example` | A template for your own `.env` file with the mail and database settings. `.env` itself never goes to GitHub |
| `wsgi.py` | Entry point for PythonAnywhere (not used on your laptop or on Vercel) |
| `.vercelignore` | Files Vercel never uploads, such as `.env` and the local database |
| `templates/` | The HTML pages |
| `public/static/css/` | `base.css` (shared), `plain.css` (plain design), `game.css` (game design), `admin.css` (dashboard) |
| `public/static/js/` | `app.js` (both designs) and `game.js` (game effects, sounds, crate reel) |

## Privacy

Student emails are only visible on `/admin`. They are not in the CSV downloads or on the leaderboard. Codes are stored only as keyed hashes. The database is never committed to Git (see `.gitignore`). On Supabase, every table has row level security switched on, so Supabase's public web API cannot read them. Ask testers not to put real passwords, phone numbers, or addresses into their tasks.
