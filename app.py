"""FocusList web pages.

One website, two locked designs. Sign-up picks plain or game at random
and the account stays there. The task tools are the same. Only the game
design adds points, badges, the shop, the avatar locker, the leaderboard,
and the personal report.
"""

import hashlib
import hmac
import os
import random
import re
import secrets
from datetime import date, datetime, timedelta

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import analytics
import config
import cosmetics
import database
import gamification
import google_login
import mailer
import quests

# CSS and JavaScript live in public/static. Vercel serves the public folder
# straight to browsers, and Flask serves the same files on a laptop.
app = Flask(__name__, static_folder="public/static", static_url_path="/static")
app.config.update(
    SECRET_KEY=config.SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Only sent over https. Turned on for the hosted site in config.py.
    SESSION_COOKIE_SECURE=config.SECURE_COOKIES,
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
)

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
EMAIL_RE = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9\-]+(\.[a-z0-9\-]+)+$")
REPEAT_RULES = {"none", "daily", "weekdays", "weekly", "monthly"}
COLOR_MODES = {"system", "light", "dark"}
SOUND_RANK = {"add": 1, "buy": 1, "complete": 1, "quest": 2, "cleared": 3, "box": 4, "badge": 4, "level": 5}

# Emailed codes: how long one works, how many wrong guesses it allows, and
# how often a new one can be sent to the same address.
CODE_MINUTES = 10
CODE_TRIES = 5
CODE_GAP = timedelta(seconds=60)
CODES_PER_HOUR = 5

# After the email is proven, the person has this long to finish signing up.
VERIFIED_FOR = timedelta(minutes=30)

# A visit ends after this long with no open, visible page. The next
# request starts a new visit, even if the login cookie is still valid.
VISIT_GAP = timedelta(minutes=30)

# Background calls that should not keep a visit alive or recalculate rewards.
PASSIVE_ENDPOINTS = {"api_reminders"}

# Events the browser is allowed to record. Everything else is written by the server.
CLIENT_EVENTS = {"notification_shown", "shortcut_used"}


@app.template_filter("number")
def number_filter(value):
    if value is None:
        return "—"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _load_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = database.user_by_id(user_id)
    if not user:
        return None
    # The page templates never receive the password hash. Google accounts
    # that never chose a password have an empty one.
    user["has_password"] = bool(user.pop("password_hash", None))
    user.pop("recovery_hash", None)
    return user


def _tokens_match(sent, expected):
    if not sent or not expected or len(sent) != len(expected):
        return False
    return secrets.compare_digest(sent, expected)


def _posted_csrf():
    if request.is_json:
        data = request.get_json(silent=True) or {}
        return data.get("csrf") or request.headers.get("X-CSRF")
    return request.form.get("csrf") or request.headers.get("X-CSRF")


def _remember_sound(kind):
    current = session.get("sound")
    if current is None or SOUND_RANK[kind] >= SOUND_RANK.get(current, 0):
        session["sound"] = kind


def _announce(summary, completed=False, game=False):
    """Show reward messages after a redirect, and pick one sound."""
    if summary.get("level_up"):
        flash(f"Level {summary['level']} reached. You are now a {summary['title']}.", "level")
        _remember_sound("level")
    for badge in summary.get("badges", []):
        flash(f"{badge['emoji']} Badge earned: {badge['name']}.", "badge")
        _remember_sound("badge")
    for quest in summary.get("quests", []):
        flash(f"Quest complete: {quest['name']}. +{quest['coins']} coins.", "quest")
        _remember_sound("quest")
    if completed and game:
        _remember_sound("complete")


def _sync(user_id, completed=False, game=False):
    summary = gamification.sync_progress(user_id)
    _announce(summary, completed=completed, game=game)
    return summary


def _read_day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return config.today()


def _clean_text(value, limit):
    return (value or "").strip()[:limit]


def _repeat_rule(value):
    return value if value in REPEAT_RULES else "none"


def _reminder(value):
    value = (value or "").strip()
    if not value:
        return None
    parts = value.split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        return None
    hour, minute = int(parts[0]), int(parts[1])
    if hour > 23 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def _safe_next(value, fallback):
    """Only follow links back into this site, never to another website."""
    if value and value.startswith("/") and not value.startswith("//"):
        return value
    return fallback


def _log(user, event_type, metadata=None):
    database.log_event(user["id"], user["condition"], event_type, metadata or {}, config.stamp())


def _start_visit(user):
    """Close any open visit and start a new one."""
    database.close_open_sessions(user["id"], config.stamp())
    session["sid"] = database.start_session(user["id"], config.stamp())
    session.permanent = True
    _log(user, "session_start")


def _keep_visit(user):
    """Extend the current visit, or start a new one after a long gap.

    The login cookie lasts 30 days, so a visit cannot simply mean "a login".
    Someone who comes back the next day without logging in again starts a
    new visit here. The old one ends at the last moment the page was seen.
    """
    sid = session.get("sid")
    row = database.session_by_id(sid) if sid else None
    if row and row["user_id"] == user["id"] and not row["ended_at"]:
        last_seen = datetime.fromisoformat(row["last_seen_at"] or row["started_at"])
        if config.now() - last_seen <= VISIT_GAP:
            database.touch_session(sid, config.stamp())
            return
    _start_visit(user)


def _login_session(user):
    session.clear()
    session["csrf"] = secrets.token_hex(16)
    session["user_id"] = user["id"]
    _start_visit(user)


def _require_user():
    user = _load_user()
    if not user:
        flash("Log in to see your list.")
        return None
    return user


def _require_game(user):
    # Plain accounts get "not found" so the extra pages are not advertised.
    if user["condition"] != "game":
        abort(404)


def _page(user, name):
    _log(user, "page_view", {"page": name})


# ---------- Email and emailed codes ----------


def _clean_email(value):
    """The address in lower case if it looks like a real email, otherwise None."""
    email = (value or "").strip().lower()
    if len(email) > 120 or not EMAIL_RE.fullmatch(email):
        return None
    return email


def _bad_email():
    return "Enter a full email address, like name@example.com."


def _email_code_hash(email, purpose, code):
    # Keyed with the secret key, so a copy of the database cannot be used to guess codes.
    message = f"{purpose}:{email}:{code}".encode()
    return hmac.new(config.SECRET_KEY.encode(), message, hashlib.sha256).hexdigest()


def _send_email_code(email, purpose):
    """Email a new 6-digit code. Returns an error message, or None when it was sent."""
    if not mailer.is_configured():
        return "Email codes are not set up on this site yet. Ask the person running the study."
    now = config.now()
    latest = database.latest_email_code(email, purpose)
    if latest and now - datetime.fromisoformat(latest["created_at"]) < CODE_GAP:
        return "A code was sent less than a minute ago. Check your inbox and spam folder, or wait a minute."
    hour_ago = (now - timedelta(hours=1)).isoformat(timespec="seconds")
    if database.email_codes_since(email, hour_ago) >= CODES_PER_HOUR:
        return "Too many codes were sent to this email. Try again in an hour."
    code = f"{secrets.randbelow(1_000_000):06d}"
    if not mailer.send_code(email, code, purpose, CODE_MINUTES):
        return "The email could not be sent. Try again in a few minutes."
    expires = (now + timedelta(minutes=CODE_MINUTES)).isoformat(timespec="seconds")
    database.add_email_code(email, purpose, _email_code_hash(email, purpose, code), config.stamp(), expires)
    return None


def _check_email_code(email, purpose, typed):
    """Use up the code if it is right. Returns an error message, or None when it matched."""
    row = database.latest_email_code(email, purpose)
    if not row or row["used_at"]:
        return "Send yourself a new code first."
    if config.now() > datetime.fromisoformat(row["expires_at"]):
        return f"That code has expired. Codes work for {CODE_MINUTES} minutes. Send a new one."
    if row["attempts"] >= CODE_TRIES:
        return "Too many wrong tries. Send a new code."
    database.count_email_code_try(row["id"])
    code = re.sub(r"\D", "", typed or "")
    if len(code) != 6 or not hmac.compare_digest(_email_code_hash(email, purpose, code), row["code_hash"]):
        left = CODE_TRIES - row["attempts"] - 1
        return f"That code is not right. {left} {'try' if left == 1 else 'tries'} left." if left else "Too many wrong tries. Send a new code."
    database.use_email_code(row["id"], config.stamp())
    return None


def _pending(purpose):
    """The email waiting for a code on this browser, if it is for this job."""
    pending = session.get("pending_code")
    if pending and pending.get("purpose") == purpose:
        return pending["email"]
    return None


def _mark_verified(email, via):
    session.pop("pending_code", None)
    until = (config.now() + VERIFIED_FOR).isoformat(timespec="seconds")
    session["verified_email"] = {"email": email, "via": via, "until": until}


def _verified():
    """The proven email waiting to become an account, or None."""
    verified = session.get("verified_email")
    if not verified or config.now() > datetime.fromisoformat(verified["until"]):
        session.pop("verified_email", None)
        return None
    return verified


def _google_redirect_uri():
    # The hosted site sits behind https, even when Flask itself sees http.
    scheme = "https" if config.SECURE_COOKIES else request.scheme
    return url_for("google_callback", _external=True, _scheme=scheme)


# ---------- Tasks ----------


def _task_view(item):
    item["done"] = item["day"]["status"] == "done"
    return item


def _set_done(user, day_row, done):
    """Mark one day's task finished or not, and pay or refund game coins."""
    if done and day_row["status"] != "done":
        coins = 0
        if user["condition"] == "game":
            coins = gamification.task_coins(user)
            database.add_coins(user["id"], coins)
        database.update_task_day(
            day_row["id"],
            user["id"],
            status="done",
            completed_at=config.stamp(),
            coins_awarded=coins,
        )
        _log(user, "task_completed", {"task_id": day_row["task_id"], "day": day_row["day"], "coins": coins})
        return "done"
    if not done and day_row["status"] == "done":
        if day_row["coins_awarded"]:
            database.add_coins(user["id"], -int(day_row["coins_awarded"]))
        database.update_task_day(day_row["id"], user["id"], status="open", completed_at=None, coins_awarded=0)
        _log(user, "task_uncompleted", {"task_id": day_row["task_id"], "day": day_row["day"]})
        return "open"
    return None


@app.before_request
def prepare_request():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    if request.method == "POST" and not _tokens_match(_posted_csrf(), session.get("csrf", "")):
        abort(400)
    if request.endpoint == "static" or request.endpoint in PASSIVE_ENDPOINTS:
        return
    user = _load_user()
    if user:
        _keep_visit(user)
        # New day, streak freeze, and quest rewards are applied before the page draws.
        # Background calls skip this because they cannot earn anything.
        if not request.path.startswith("/api/"):
            _sync(user["id"])


@app.teardown_appcontext
def close_connection(error):
    database.close_db(error)


@app.context_processor
def inject_page():
    user = _load_user()
    gamified = bool(user and user["condition"] == "game")
    return {
        "user": user,
        "gamified": gamified,
        "csrf": session.get("csrf", ""),
        "hud": gamification.hud(user) if gamified else None,
        "sound": session.pop("sound", None),
        "color_mode": (user or {}).get("color_mode") or "system",
        "asset": _asset_url,
        "google_login": google_login.is_configured(),
        "mail_ready": mailer.is_configured(),
        # Vercel sets VERCEL=1. Its visitor counter only exists on Vercel.
        "on_vercel": bool(os.environ.get("VERCEL")),
        "online_db": database.POSTGRES,
    }


def _asset_url(filename):
    """Static file link with a version number, so browsers fetch new CSS and JS after an update."""
    path = os.path.join(app.static_folder, filename)
    try:
        version = int(os.path.getmtime(path))
    except OSError:
        version = 0
    return url_for("static", filename=filename, v=version)


ERROR_MESSAGES = {
    400: "That form is out of date. Go back, refresh, and try again.",
    403: "You need to log in to do that.",
    404: "That page is not available.",
    405: "That link only works from a button on the site.",
    500: "Something broke on our side. Try again in a moment.",
}


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(405)
@app.errorhandler(500)
def error_page(error):
    code = getattr(error, "code", 500) or 500
    if request.path.startswith("/api/"):
        return {"ok": False, "error": ERROR_MESSAGES.get(code)}, code
    return render_template("error.html", message=ERROR_MESSAGES.get(code, ERROR_MESSAGES[500])), code


# ---------- Accounts ----------


@app.get("/")
def home():
    if _load_user():
        return redirect(url_for("tasks"))
    return render_template("landing.html")


def _create_account(username, email, password_hash, via):
    # The study compares two designs. The site chooses one at random
    # and this account stays on that design. People do not pick a side,
    # because choosing would make the comparison unfair.
    condition = random.choice(["plain", "game"])
    user = database.create_user(username, email, password_hash, condition, config.stamp())
    _login_session(user)
    _log(user, "signup", {"condition": condition, "via": via})
    return user


@app.route("/signup", methods=["GET", "POST"])
def signup():
    """Step 1 of 3: the email. A code is emailed to prove it is theirs."""
    if _load_user():
        return redirect(url_for("tasks"))
    error = None
    if request.method == "POST":
        email = _clean_email(request.form.get("email"))
        if not email:
            error = _bad_email()
        elif database.user_by_email(email):
            error = "That email already has an account. Log in instead."
        else:
            error = _send_email_code(email, "signup")
            if not error:
                session["pending_code"] = {"email": email, "purpose": "signup"}
                return redirect(url_for("signup_code"))
    return render_template("signup.html", error=error)


@app.route("/signup/code", methods=["GET", "POST"])
def signup_code():
    """Step 2 of 3: type the code from the email."""
    email = _pending("signup")
    if not email:
        return redirect(url_for("signup"))
    error = None
    if request.method == "POST":
        error = _check_email_code(email, "signup", request.form.get("code"))
        if not error:
            _mark_verified(email, "code")
            return redirect(url_for("signup_finish"))
    return render_template("code.html", email=email, purpose="signup", error=error)


@app.route("/signup/finish", methods=["GET", "POST"])
def signup_finish():
    """Step 3 of 3: a name, a password, and the school project note."""
    if _load_user():
        return redirect(url_for("tasks"))
    verified = _verified()
    if not verified:
        flash("Start again with your email.", "error")
        return redirect(url_for("signup"))
    email = verified["email"]
    if database.user_by_email(email):
        session.pop("verified_email", None)
        flash("That email already has an account. Log in instead.", "error")
        return redirect(url_for("login"))
    # Someone who came through Google may skip the password and always use Google.
    password_optional = verified["via"] == "google"
    error = None
    if request.method == "POST":
        username = _clean_text(request.form.get("username"), 20)
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm") or ""
        if not USERNAME_RE.fullmatch(username):
            error = "Use 3 to 20 letters, numbers, or underscores."
        elif database.user_by_username(username):
            error = "That name is already taken."
        elif (password or not password_optional) and len(password) < 6:
            error = "Use a password of at least 6 characters."
        elif password != confirm:
            error = "The two passwords do not match."
        elif request.form.get("consent") != "yes":
            error = "Tick the box to confirm you understand the school project note."
        else:
            password_hash = generate_password_hash(password) if password else ""
            user = _create_account(username, email, password_hash, verified["via"])
            flash(f"Welcome to FocusList, {user['username']}.")
            return redirect(url_for("tasks"))
    return render_template("signup_finish.html", email=email, error=error, password_optional=password_optional)


@app.post("/code/resend")
def resend_code():
    purpose = request.form.get("purpose")
    email = _pending(purpose) if purpose in ("signup", "reset") else None
    if not email:
        return redirect(url_for("login"))
    error = _send_email_code(email, purpose)
    if error:
        flash(error, "error")
    else:
        flash(f"A new code was sent to {email}.")
    return redirect(url_for("signup_code" if purpose == "signup" else "forgot_code"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if _load_user():
        return redirect(url_for("tasks"))
    error = None
    if request.method == "POST":
        email = _clean_email(request.form.get("email"))
        password = request.form.get("password") or ""
        user = database.user_by_email(email) if email else None
        if not email:
            error = _bad_email()
        # One message either way, so the form does not reveal which emails have accounts.
        elif not user or not user["password_hash"] or not check_password_hash(user["password_hash"], password):
            error = "That email or password does not match."
            if google_login.is_configured():
                error += " If you joined with Google, use Continue with Google."
        else:
            _login_session(user)
            return redirect(url_for("tasks"))
    return render_template("login.html", error=error)


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    """Forgot the password: a code sent to their email lets them choose a new one."""
    if _load_user():
        return redirect(url_for("profile"))
    error = None
    if request.method == "POST":
        email = _clean_email(request.form.get("email"))
        if not email:
            error = _bad_email()
        elif not database.user_by_email(email):
            error = "No account uses that email. Check for typos, or create an account."
        else:
            error = _send_email_code(email, "reset")
            if not error:
                session["pending_code"] = {"email": email, "purpose": "reset"}
                return redirect(url_for("forgot_code"))
    return render_template("forgot.html", error=error)


@app.route("/forgot/code", methods=["GET", "POST"])
def forgot_code():
    email = _pending("reset")
    if not email:
        return redirect(url_for("forgot"))
    error = None
    if request.method == "POST":
        password = request.form.get("password") or ""
        # The passwords are checked first, so a typo there does not use up a code try.
        if len(password) < 6:
            error = "Use a new password of at least 6 characters."
        elif password != (request.form.get("confirm") or ""):
            error = "The two passwords do not match."
        else:
            error = _check_email_code(email, "reset", request.form.get("code"))
        user = database.user_by_email(email)
        if not error and user:
            database.set_password(user["id"], generate_password_hash(password))
            _login_session(user)
            _log(user, "password_reset", {"by": "email_code"})
            flash(f"Password changed. Welcome back, {user['username']}.")
            return redirect(url_for("tasks"))
    return render_template("code.html", email=email, purpose="reset", error=error)


@app.get("/auth/google")
def google_start():
    if not google_login.is_configured():
        abort(404)
    if _load_user():
        return redirect(url_for("tasks"))
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    session["google"] = {"state": state, "nonce": nonce}
    return redirect(google_login.sign_in_url(_google_redirect_uri(), state, nonce))


@app.get("/auth/google/callback")
def google_callback():
    """Google sends the person back here. Log them in, or finish making their account."""
    if not google_login.is_configured():
        abort(404)
    saved = session.pop("google", None)
    code = request.args.get("code")
    if not saved or not code or not _tokens_match(request.args.get("state") or "", saved["state"]):
        flash("Google sign-in was cancelled or timed out. Try again.", "error")
        return redirect(url_for("login"))
    try:
        email = google_login.verified_email(code, _google_redirect_uri(), saved["nonce"])
    except google_login.GoogleLoginError as problem:
        flash(str(problem), "error")
        return redirect(url_for("login"))
    if not _clean_email(email):
        flash("Google did not share a usable email address. Try another account.", "error")
        return redirect(url_for("login"))
    user = database.user_by_email(email)
    if user:
        _login_session(user)
        return redirect(url_for("tasks"))
    _mark_verified(email, "google")
    return redirect(url_for("signup_finish"))


@app.post("/logout")
def logout():
    user = _load_user()
    if user and session.get("sid"):
        database.end_session(session["sid"], config.stamp())
        _log(user, "session_end")
    session.clear()
    flash("You have logged out.")
    return redirect(url_for("home"))


# ---------- Task list ----------


@app.get("/tasks")
def tasks():
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    day = _read_day(request.args.get("date"))
    today = config.today()
    _page(user, "tasks")
    rows = [_task_view(item) for item in gamification.materialize_day(user["id"], day)]
    done_count = sum(1 for item in rows if item["done"])
    all_tasks = database.tasks_for_user(user["id"])
    all_days = database.task_days_for_user(user["id"])
    return render_template(
        "tasks.html",
        day=day,
        day_label=_day_label(day, today),
        prev_day=day - timedelta(days=1),
        next_day=day + timedelta(days=1),
        today=today,
        rows=rows,
        done_count=done_count,
        total_count=len(rows),
        week=gamification.week_strip(all_tasks, all_days, day, today),
        missed=gamification.missed_tasks(all_tasks, all_days, today) if day == today else [],
        focus_new=request.args.get("focus") == "new",
    )


def _day_label(day, today):
    gap = (day - today).days
    if gap == 0:
        return "Today"
    if gap == 1:
        return "Tomorrow"
    if gap == -1:
        return "Yesterday"
    return day.strftime("%A")


@app.post("/tasks/add")
def add_task():
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    day = _read_day(request.form.get("day"))
    title = _clean_text(request.form.get("title"), 120)
    notes = _clean_text(request.form.get("notes"), 500)
    due = _read_day(request.form.get("due_date"))
    if not title:
        flash("Add a task name first.")
        return redirect(url_for("tasks", date=day.isoformat()))
    reminder = _reminder(request.form.get("reminder_time"))
    repeat = _repeat_rule(request.form.get("repeat_rule"))
    database.create_task(user["id"], title, notes, due.isoformat(), reminder, repeat, config.stamp())
    _log(user, "task_created", {"due": due.isoformat(), "reminder": bool(reminder), "repeat": repeat})
    _sync(user["id"])
    if user["condition"] == "game":
        _remember_sound("add")
    flash("Task added.")
    return redirect(url_for("tasks", date=due.isoformat()))


@app.post("/tasks/<int:task_id>/edit")
def edit_task(task_id):
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    task = database.task_for_user(task_id, user["id"])
    day = _read_day(request.form.get("day"))
    if not task:
        abort(404)
    title = _clean_text(request.form.get("title"), 120)
    if not title:
        flash("The task needs a name.")
        return redirect(url_for("tasks", date=day.isoformat()))
    database.update_task(
        task_id,
        user["id"],
        title=title,
        notes=_clean_text(request.form.get("notes"), 500),
        due_date=_read_day(request.form.get("due_date")).isoformat(),
        reminder_time=_reminder(request.form.get("reminder_time")),
        repeat_rule=_repeat_rule(request.form.get("repeat_rule")),
    )
    _log(user, "task_edited", {"task_id": task_id})
    _sync(user["id"])
    flash("Task saved.")
    return redirect(url_for("tasks", date=day.isoformat()))


@app.post("/tasks/<int:task_id>/delete")
def delete_task(task_id):
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    task = database.task_for_user(task_id, user["id"])
    day = _read_day(request.form.get("day"))
    if not task:
        abort(404)
    refund = sum(
        int(row["coins_awarded"] or 0)
        for row in database.task_days_for_user(user["id"])
        if row["task_id"] == task_id
    )
    if refund:
        database.add_coins(user["id"], -refund)
    database.delete_task(task_id, user["id"])
    _log(user, "task_deleted", {"task_id": task_id})
    _sync(user["id"])
    flash("Task deleted.")
    return redirect(url_for("tasks", date=day.isoformat()))


@app.post("/tasks/<int:task_id>/toggle")
def toggle_task(task_id):
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    task = database.task_for_user(task_id, user["id"])
    day = _read_day(request.form.get("day"))
    if not task or not gamification.occurs_on(task, day):
        abort(404)
    day_row = database.task_day(task_id, day.isoformat())
    if day_row is None:
        day_row = database.create_task_day(task_id, user["id"], day.isoformat())
    result = _set_done(user, day_row, day_row["status"] != "done")
    game = user["condition"] == "game"
    if result == "done" and game:
        _celebrate_if_cleared(user, day)
    _sync(user["id"], completed=(result == "done"), game=game)
    # just= highlights the task that was just finished, for the game animation.
    target = {"date": day.isoformat()}
    if result == "done":
        target["just"] = task_id
    return redirect(url_for("tasks", **target))


def _celebrate_if_cleared(user, day):
    """Game design only: a message and sound when the last task of a day is finished."""
    items = gamification.materialize_day(user["id"], day)
    if items and all(item["day"]["status"] == "done" for item in items):
        flash("Every task for this day is done. Well played!", "cleared")
        _remember_sound("cleared")


@app.post("/tasks/<int:task_id>/move")
def move_task(task_id):
    """Move an unfinished one-day task from an earlier date to today."""
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    task = database.task_for_user(task_id, user["id"])
    today = config.today()
    if not task or task["repeat_rule"] != "none" or task["due_date"] >= today.isoformat():
        abort(404)
    old_due = task["due_date"]
    old_row = database.task_day(task_id, old_due)
    if old_row and old_row["status"] == "done":
        abort(404)
    database.update_task(task_id, user["id"], due_date=today.isoformat())
    # The old day's row is no longer due, so it goes.
    if old_row:
        database.delete_task_day(old_row["id"], user["id"])
    _log(user, "task_rescheduled", {"task_id": task_id, "from": old_due, "to": today.isoformat()})
    _sync(user["id"])
    flash("Moved to today.")
    return redirect(url_for("tasks"))


@app.post("/tasks/toggle-all")
def toggle_all():
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    day = _read_day(request.form.get("day"))
    rows = gamification.materialize_day(user["id"], day)
    if not rows:
        flash("There are no tasks on this day.")
        return redirect(url_for("tasks", date=day.isoformat()))
    any_open = any(item["day"]["status"] != "done" for item in rows)
    completed = False
    for item in rows:
        if _set_done(user, item["day"], any_open) == "done":
            completed = True
    game = user["condition"] == "game"
    if completed and game:
        _celebrate_if_cleared(user, day)
    _sync(user["id"], completed=completed, game=game)
    if not (completed and game):
        flash("Marked all done." if any_open else "Marked all not done.")
    return redirect(url_for("tasks", date=day.isoformat()))


@app.post("/tasks/clear")
def clear_tasks():
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    refund = database.delete_all_tasks(user["id"])
    if refund:
        database.add_coins(user["id"], -int(refund))
    _log(user, "tasks_cleared")
    _sync(user["id"])
    flash("All tasks cleared.")
    return redirect(url_for("tasks"))


# ---------- Background calls from the browser ----------


@app.get("/api/reminders")
def api_reminders():
    user = _load_user()
    if not user:
        abort(403)
    return {"reminders": gamification.due_reminders(user)}


@app.post("/api/reminders/dismiss")
def api_dismiss():
    user = _load_user()
    if not user:
        abort(403)
    data = request.get_json(silent=True) or {}
    day_row = database.task_day_for_user(data.get("id"), user["id"])
    if not day_row:
        abort(404)
    database.update_task_day(day_row["id"], user["id"], reminder_dismissed=1)
    _log(user, "reminder_dismissed", {"task_id": day_row["task_id"]})
    return {"ok": True}


@app.post("/api/heartbeat")
def api_heartbeat():
    """Updates the visit clock so session length is not stuck at login time."""
    if not _load_user():
        abort(403)
    return {"ok": True}


@app.post("/api/event")
def api_event():
    user = _load_user()
    if not user:
        abort(403)
    data = request.get_json(silent=True) or {}
    event_type = data.get("event_type")
    if event_type not in CLIENT_EVENTS:
        abort(400)
    _log(user, event_type, {"title": _clean_text(data.get("title"), 120)})
    return {"ok": True}


# ---------- Calendar and profile (both designs) ----------


@app.get("/calendar")
def calendar_page():
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    today = config.today()
    try:
        year = int(request.args.get("year", today.year))
        month = int(request.args.get("month", today.month))
        if month < 1 or month > 12 or year < 2000 or year > 2100:
            raise ValueError
    except ValueError:
        year, month = today.year, today.month
    _page(user, "calendar")
    return render_template("calendar.html", calendar=gamification.calendar_cells(user, year, month))


@app.get("/profile")
def profile():
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    _page(user, "profile")
    stats = gamification.profile_stats(user) if user["condition"] == "game" else None
    return render_template("profile.html", stats=stats)


@app.post("/profile/account")
def save_account():
    """Change the name or the password. Works on both designs."""
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    action = request.form.get("action")

    # Google accounts with no password yet can set one without a current password.
    full = database.user_by_id(user["id"])
    if full["password_hash"] and not check_password_hash(full["password_hash"], request.form.get("current") or ""):
        flash("Your current password does not match.", "error")
        return redirect(url_for("profile") + "#account")

    if action == "username":
        username = _clean_text(request.form.get("username"), 20)
        taken = database.user_by_username(username)
        if not USERNAME_RE.fullmatch(username):
            flash("Use 3 to 20 letters, numbers, or underscores.", "error")
        elif taken and taken["id"] != user["id"]:
            flash("That name is already taken.", "error")
        else:
            database.set_username(user["id"], username)
            _log(user, "username_changed")
            flash(f"Your name is now {username}.")
    elif action == "password":
        password = request.form.get("password") or ""
        if len(password) < 6:
            flash("Use a new password of at least 6 characters.", "error")
        elif password != (request.form.get("confirm") or ""):
            flash("The two new passwords do not match.", "error")
        else:
            database.set_password(user["id"], generate_password_hash(password))
            _log(user, "password_changed")
            flash("Password changed." if full["password_hash"] else "Password set. You can now log in with your email and password too.")
    return redirect(url_for("profile") + "#account")


@app.post("/mode")
def set_mode():
    """Plain design: light, dark, or follow the device."""
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    mode = request.form.get("mode")
    if mode in COLOR_MODES:
        database.update_user(user["id"], color_mode=mode)
        _log(user, "color_mode_changed", {"mode": mode})
    return redirect(_safe_next(request.form.get("next"), url_for("tasks")))


# ---------- Game design only ----------


@app.route("/avatar", methods=["GET", "POST"])
def avatar():
    """The wardrobe: pick a skin, wear one item per slot, choose a theme."""
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    _require_game(user)
    if request.method == "POST":
        action = request.form.get("action")
        if action == "avatar":
            if gamification.set_avatar(user, request.form.get("avatar_id")):
                _log(user, "avatar_changed", {"avatar": request.form.get("avatar_id")})
                flash("New skin on.")
            else:
                flash("That skin is still locked.", "error")
        elif action == "wear":
            slot, key = request.form.get("slot"), request.form.get("key") or ""
            if gamification.wear(user, slot, key):
                _log(user, "item_worn", {"slot": slot, "item": key})
                flash("Took it off." if not key else "Looking good.")
            else:
                flash("You need to own that item first.", "error")
        elif action == "theme":
            if gamification.set_theme(user, request.form.get("theme")):
                _log(user, "theme_changed", {"theme": request.form.get("theme")})
                flash("Theme changed.")
            else:
                flash("Buy that theme in the shop first.", "error")
        return redirect(url_for("avatar"))
    _page(user, "avatar")
    return render_template("avatar.html", locker=gamification.locker(user))


@app.route("/shop", methods=["GET", "POST"])
def shop():
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    _require_game(user)
    if request.method == "POST":
        key = request.form.get("item_key")
        if key == cosmetics.SHOWCASE["key"]:
            result = gamification.open_showcase(user)
        else:
            result = gamification.buy_item(user, key)
        _after_purchase(result)
        _sync(user["id"])
        return redirect(url_for("shop"))
    _page(user, "shop")
    return render_template("shop.html", shop=gamification.shop_view(user), reveal=_take_reveal(user))


def _after_purchase(result):
    """Messages after spending coins. A crate saves its prize for the reel on the next page."""
    if "error" in result:
        flash(result["error"], "error")
    elif "won" in result:
        prize = result["won"]
        # Only what the reel needs: the session lives in a small cookie.
        session["reveal"] = {
            "item": {"key": prize["key"], "duplicate": prize["duplicate"]},
            "rarity": result["rarity"],
            "crate": result.get("crate", gamification.BOX["key"]),
        }
        _remember_sound("level" if result["rarity"] in ("legendary", "mythic") else "box")
    else:
        flash(result["message"])
        _remember_sound("buy")


def _take_reveal(user):
    """The crate that was just opened, with the prize details and the spinning reel."""
    reveal = session.pop("reveal", None)
    if not reveal:
        return None
    key = reveal["item"]["key"]
    if reveal.get("crate") == cosmetics.SHOWCASE["key"]:
        prize = cosmetics.card(key)
        if not prize:
            return None
        reveal["item"] = dict(prize, duplicate=reveal["item"]["duplicate"])
        reveal["refund"] = cosmetics.SHOWCASE_REFUND
    else:
        prize = gamification.accessory(key)
        if not prize:
            return None
        reveal["item"] = dict(prize, kind="gear", duplicate=reveal["item"]["duplicate"])
        reveal["refund"] = gamification.BOX_REFUND
        # Show the prize on the player's own character, even if it was a duplicate.
        reveal["look"] = gamification.try_on(gamification.look_for(database.user_by_id(user["id"])), prize["slot"], key)
    crate = cosmetics.SHOWCASE if reveal.get("crate") == cosmetics.SHOWCASE["key"] else gamification.BOX
    reveal["crate_name"] = crate["name"]
    reveal["reel"] = gamification.crate_reel(reveal)
    reveal["win_index"] = cosmetics.REEL_WIN
    return reveal


@app.route("/collection", methods=["GET", "POST"])
def collection():
    """Trading cards: banners, titles, and skins, including numbered limited drops."""
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    _require_game(user)
    if request.method == "POST":
        action = request.form.get("action")
        key = request.form.get("key") or ""
        if action == "claim":
            result = gamification.claim_drop(user, key)
        elif action == "buy":
            result = gamification.buy_card(user, key)
        elif action == "open":
            result = gamification.open_showcase(user)
        else:
            result = {"error": "Pick something first."}
        _after_purchase(result)
        if action == "claim" and "message" in result:
            _remember_sound("level")
        _sync(user["id"])
        return redirect(url_for("collection") + ("#drops" if action == "claim" else ""))
    _page(user, "collection")
    return render_template("collection.html", collection=gamification.collection_view(user), reveal=_take_reveal(user))


@app.route("/banner", methods=["GET", "POST"])
def banner():
    """Choose the profile banner wallpaper, a title, and up to three pinned badges."""
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    _require_game(user)
    if request.method == "POST":
        # The studio form always sends its pins. An Equip button elsewhere (the collection)
        # sends only a wallpaper or a title, so the pins stay as they are.
        if request.form.get("pins_sent"):
            pins = request.form.getlist("pins")
        else:
            pins = gamification.item_list(user.get("pinned_badges"))
        if len(pins) > gamification.MAX_PINS:
            flash(f"Only {gamification.MAX_PINS} badges fit on a banner. Unpin one first.", "error")
            return redirect(url_for("banner"))
        changed = gamification.save_banner(
            user,
            request.form.get("banner") or user["banner_key"],
            request.form.get("title", user["title_key"]),
            pins,
        )
        if changed:
            _log(user, "banner_changed", {"banner": request.form.get("banner"), "title": request.form.get("title"), "pins": pins})
            _sync(user["id"])
            flash("Banner saved.")
        if request.form.get("back") == "collection":
            return redirect(url_for("collection"))
        return redirect(url_for("banner"))
    _page(user, "banner")
    return render_template("banner.html", editor=gamification.banner_editor(user))


@app.get("/leaderboard")
def leaderboard():
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    _require_game(user)
    span = request.args.get("span")
    if span not in ("all", "trophies"):
        span = "week"
    _page(user, "leaderboard")
    if span == "trophies":
        # Trophy road is not live yet: show the leagues and the planned rules.
        families = cosmetics.league_families()
        picked = request.args.get("league")
        if picked not in {family["key"] for family in families}:
            picked = families[0]["key"]
        return render_template("leaderboard.html", rows=gamification.leaderboard("all"), span=span,
                               families=families, picked=picked, rules=cosmetics.TROPHY_RULES)
    return render_template("leaderboard.html", rows=gamification.leaderboard(span), span=span)


@app.get("/report")
def report():
    user = _require_user()
    if not user:
        return redirect(url_for("login"))
    _require_game(user)
    span = request.args.get("span", "week")
    if span not in {"week", "month", "year"}:
        span = "week"
    _page(user, "report")
    return render_template("report.html", report=gamification.report_for(user, span))


# ---------- Admin dashboard ----------


def _settle_everyone():
    """Update every account before the results are shown.

    A streak normally updates when that person opens the site. Doing it
    here as well means a missed day is already included if they have not
    logged in today.
    """
    for person in database.all_users():
        gamification.sync_progress(person["id"], visiting=False)


def _require_admin():
    if not session.get("is_admin"):
        abort(403)


@app.get("/research")
def research():
    # The old address still works.
    return redirect(url_for("admin"))


@app.route("/admin", methods=["GET", "POST"])
def admin():
    error = None
    if request.method == "POST":
        if _tokens_match(request.form.get("password") or "", config.ADMIN_PASSWORD):
            session["is_admin"] = True
            return redirect(url_for("admin"))
        error = "That password does not match."
    if not session.get("is_admin"):
        return render_template("admin_login.html", error=error)
    _settle_everyone()
    return render_template(
        "admin.html",
        report=analytics.dashboard(),
        notice=session.pop("admin_notice", None),
        quest_admin=analytics.quest_admin(),
        metrics=quests.METRICS,
        today=config.today(),
    )


@app.post("/admin/quests")
def admin_add_quest():
    """An event quest that every game account sees on the chosen days."""
    _require_admin()
    title = _clean_text(request.form.get("title"), 80)
    metric = request.form.get("metric")
    start = _read_day(request.form.get("start_day"))
    end = _read_day(request.form.get("end_day") or start.isoformat())
    try:
        target = max(1, min(int(request.form.get("target") or 1), 1000))
        reward = max(1, min(int(request.form.get("reward") or 25), 500))
    except ValueError:
        target, reward = 1, 25
    if not title or metric not in quests.METRICS:
        session["admin_notice"] = "The quest needs a name and something to count."
    elif end < start:
        session["admin_notice"] = "The last day cannot be before the first day."
    else:
        emoji = _clean_text(request.form.get("emoji"), 8) or "⭐"
        database.add_custom_quest(title, emoji, metric, target, reward, start.isoformat(), end.isoformat(), config.stamp())
        when = start.strftime("%d %b") if start == end else start.strftime("%d %b") + " to " + end.strftime("%d %b")
        session["admin_notice"] = f"Event quest '{title}' added for {when}. Every game account sees it on those days."
    return redirect(url_for("admin") + "#quests")


@app.post("/admin/quests/<int:quest_id>/delete")
def admin_delete_quest(quest_id):
    _require_admin()
    row = database.custom_quest(quest_id)
    if not row:
        abort(404)
    database.delete_custom_quest(quest_id)
    session["admin_notice"] = f"Removed the event quest '{row['title']}'. Coins already paid for it stay paid."
    return redirect(url_for("admin") + "#quests")


@app.post("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin"))


@app.post("/admin/users/<int:user_id>/reset")
def admin_reset(user_id):
    """Give someone a temporary password when the emailed reset code cannot reach them."""
    _require_admin()
    person = database.user_by_id(user_id)
    if not person:
        abort(404)
    temporary = secrets.token_urlsafe(6)
    database.set_password(user_id, generate_password_hash(temporary))
    _log(person, "password_reset", {"by": "admin"})
    session["admin_notice"] = f"New password for {person['username']}: {temporary} — give it to them and ask them to change it on their profile."
    return redirect(url_for("admin") + "#people")


@app.post("/admin/users/<int:user_id>/delete")
def admin_delete(user_id):
    """Remove a test account and everything it recorded."""
    _require_admin()
    person = database.user_by_id(user_id)
    if not person:
        abort(404)
    database.delete_user(user_id)
    session["admin_notice"] = f"Deleted {person['username']} and all of their data."
    return redirect(url_for("admin") + "#people")


@app.post("/admin/reset")
def admin_reset_all():
    """Empty every table so the study can start again. A copy is saved first."""
    _require_admin()
    if (request.form.get("confirm") or "").strip().upper() != "RESET":
        session["admin_notice"] = "Nothing was deleted. Type RESET in the box to confirm a reset."
        return redirect(url_for("admin") + "#reset")
    saved_to = database.reset_study_data(f"{config.now():%Y-%m-%d-%H%M%S}")
    session["admin_notice"] = (f"Study data reset. Every account, task, and action is gone. "
                               f"A copy of the old data was saved in {saved_to}.")
    return redirect(url_for("admin"))


@app.get("/admin/people.csv")
def export_people():
    _require_admin()
    _settle_everyone()
    return _csv_response(analytics.people_csv(analytics.dashboard()), "focuslist-people.csv")


@app.get("/admin/events.csv")
def export_events():
    _require_admin()
    return _csv_response(analytics.events_csv(), "focuslist-events.csv")


def _csv_response(text, filename):
    return app.response_class(
        text,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def require_online_settings():
    """Refuse to start a public site that still has unsafe or missing settings."""
    # With the starting passwords anyone could open the dashboard or forge logins.
    if config.SECRET_KEY == "dev-only-change-me" or config.ADMIN_PASSWORD == "study-admin":
        raise RuntimeError("Set SECRET_KEY and ADMIN_PASSWORD before putting FocusList online. See DEPLOY_SIMPLE.md.")
    # Without a mail server nobody could sign up with an email code.
    if not mailer.is_configured():
        raise RuntimeError("Set MAIL_SERVER, MAIL_USERNAME, and MAIL_PASSWORD so sign-up codes can be emailed. See DEPLOY_SIMPLE.md.")
    # Vercel cannot keep a SQLite file, so it needs the online database.
    if os.environ.get("VERCEL") and not config.DATABASE_URL:
        raise RuntimeError("Set DATABASE_URL to the Supabase connection string. See DEPLOY_SIMPLE.md.")


# Vercel runs this file directly (it sets VERCEL=1), so the checks happen here.
# Other hosts start from wsgi.py, which runs the same checks.
if os.environ.get("VERCEL"):
    require_online_settings()

# Create any missing tables as soon as the app starts.
database.init_db()


def _port_is_free(port):
    """True when this program can have the port to itself.

    Windows can let two programs listen on 5000 at once. The browser then
    opens whichever started first. The calendar app was already on 5000,
    so FocusList must not share that port.
    """
    import socket

    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        probe.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        probe.close()


if __name__ == "__main__":
    # Stay in this project folder even if the command was started elsewhere.
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    port = 5000 if _port_is_free(5000) else 5050
    if port != 5000 and not _port_is_free(5050):
        raise SystemExit("Ports 5000 and 5050 are both in use. Close the other site and try again.")
    if port != 5000:
        print("Port 5000 is already used by another program.")
        print("FocusList will not share it, or the browser would open that other site.")
    print("Starting FocusList from", os.path.abspath(__file__))
    print("Open http://127.0.0.1:%s" % port)
    # use_reloader=False keeps this file running. The reloader on Windows
    # can restart with a different Python and a different project.
    app.run(host="127.0.0.1", port=port, debug=True, use_reloader=False)
