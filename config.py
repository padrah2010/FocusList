"""Settings for FocusList.

Change the admin password before you share the site. You can also set
environment variables with the same names instead of editing this file.
"""

import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Folder that contains this project, so the database path works no matter
# which directory you start the program from.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_env_file():
    """Read settings such as MAIL_PASSWORD from a .env file in this folder.

    The file is optional and never goes to GitHub (see .gitignore). Copy
    .env.example to .env and fill it in. Real environment variables win.
    """
    path = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.split("=", 1)
            os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


_load_env_file()

# Used to protect login cookies. Use a long random value on the public site.
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")

# Password for the /admin dashboard. This is not a normal user account.
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "study-admin")

# Set SECURE_COOKIES=1 on the hosted site. Login cookies are then only sent
# over https, so nobody on the same Wi-Fi can copy them.
SECURE_COOKIES = os.environ.get("SECURE_COOKIES") == "1"

# All "today" and streak checks use this clock. India is the default
# because that is where the project is being made.
TIMEZONE = os.environ.get("TIMEZONE", "Asia/Kolkata")

# The mail account (SMTP) that sends the 6-digit sign-up and password codes.
# Every code comes from MAIL_FROM. Without these settings nobody can sign up
# with an email code, on a laptop or online. For Gmail, use smtp.gmail.com,
# port 587, and an App Password (not the normal Gmail password).
MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
MAIL_FROM = os.environ.get("MAIL_FROM", "") or MAIL_USERNAME

# "Continue with Google". Both come from Google Cloud Console. Leave them
# empty and the Google button is hidden.
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")

# One SQLite file holds every account, task, and study event.
DATABASE_PATH = os.environ.get(
    "DATABASE", os.path.join(BASE_DIR, "instance", "study.db")
)

# An online PostgreSQL database, such as Supabase. When this is set it is
# used instead of the SQLite file above. Use Supabase's "Transaction pooler"
# connection string on Vercel.
DATABASE_URL = os.environ.get("DATABASE_URL", "")


def _study_zone():
    """The clock used for "today".

    Windows Python does not ship timezone names unless the tzdata package
    is installed. If that package is missing, India time is still UTC+5:30.
    """
    try:
        return ZoneInfo(TIMEZONE)
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=5, minutes=30))


def now():
    """Current local study time, saved without a timezone suffix.

    Every timestamp in the database comes from here, so "today" means the
    same thing in the task list, the streak, and the results page.
    """
    return datetime.now(_study_zone()).replace(tzinfo=None)


def today():
    """The study's current calendar day."""
    return now().date()


def stamp():
    """A text timestamp safe to store in SQLite, such as 2026-10-07T11:30:00."""
    return now().isoformat(timespec="seconds")
