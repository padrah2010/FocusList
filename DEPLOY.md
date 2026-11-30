# Put FocusList online so others can test it

This puts the site on a free PythonAnywhere account at `https://YOUR_USERNAME.pythonanywhere.com`. Anyone with an email address can sign up from a phone or laptop.

The main guide is now [DEPLOY_SIMPLE.md](DEPLOY_SIMPLE.md), which uses Supabase for the database and Vercel for the site. This page is the other route: PythonAnywhere with the database as a SQLite file. Leave `DATABASE_URL` unset here, because PythonAnywhere's free plan cannot reach Supabase.

## What you need

| Need | Why | Cost |
| --- | --- | --- |
| A PythonAnywhere account (Beginner plan) | Runs Python and keeps files on disk, so the SQLite database survives restarts | Free |
| This project folder, zipped | The code to upload | — |
| A long random `SECRET_KEY` | Protects login cookies. The site refuses to start online without one | — |
| Your own `ADMIN_PASSWORD` | Opens `/admin`. The site refuses to start online with `study-admin` | — |
| A Gmail account with an App Password | Emails the 6-digit sign-up and password codes. The site refuses to start online without it | Free |
| A Google Cloud OAuth client (optional) | Turns on **Continue with Google** | Free |

There is no paid database or other service. Reminders and the dashboard run inside the app.

Free plan limits to know about:

- The site goes to sleep if you do not log in to PythonAnywhere and press **Run until 3 months from today** on the Web tab every 3 months. You get an email reminder.
- One website, on the `pythonanywhere.com` address. A custom domain needs a paid plan.
- Limited CPU time per day. That is plenty for a class or a friends-and-family study.

Do not use a host that wipes its disk when the app sleeps (for example Render's free plan). The SQLite file, and every account and study number, would disappear.

## 1. Make the secret values

On your laptop, in PowerShell:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Copy the long line it prints. That is your `SECRET_KEY`. Also choose an admin password that nobody else will guess.

### Email and Google sign-in values

Follow steps 2 and 7 of [DEPLOY_SIMPLE.md](DEPLOY_SIMPLE.md) to get:

- A Gmail address and its 16-letter **App Password** (with no spaces). PythonAnywhere's free plan only lets the site send mail through Gmail's server, `smtp.gmail.com`.
- Optionally, a Google **Client ID** and **Client secret**. Add `https://YOUR_USERNAME.pythonanywhere.com/auth/google/callback` as an authorised redirect URI. Choose **External** and then **Publish app**, so any Google account can sign in.

## 2. Upload the code

1. Sign up at [pythonanywhere.com](https://www.pythonanywhere.com) and choose the free Beginner plan.
2. On your laptop, zip the project folder. Leave out `.venv`, `__pycache__`, and `instance`. The server makes a fresh empty database.
3. In PythonAnywhere, open **Files**, upload the zip to `/home/YOUR_USERNAME/`.
4. Open a **Bash console** and run:

```bash
cd ~
unzip Gamification_Zarar.zip -d Gamification_Zarar   # skip -d if the zip already holds the folder
cd ~/Gamification_Zarar
ls   # you should see app.py
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

If `python3.12` is not found, use the newest `python3.x` that the console offers, and pick the same version in step 3.

## 3. Create the web app

1. Open the **Web** tab and click **Add a new web app**.
2. Choose **Manual configuration** (not "Flask"), then the same Python version as above.
3. Under **Code**, set **Source code** to `/home/YOUR_USERNAME/Gamification_Zarar`.
4. Under **Virtualenv**, enter `/home/YOUR_USERNAME/Gamification_Zarar/venv`.
5. Under **Security**, turn **Force HTTPS** on.

## 4. Edit the WSGI file

On the Web tab, click the link to the WSGI configuration file. Delete everything in it and paste this, with your own values:

```python
import os
import sys

project_home = "/home/YOUR_USERNAME/Gamification_Zarar"
if project_home not in sys.path:
    sys.path.insert(0, project_home)

os.environ["SECRET_KEY"] = "paste-the-long-random-line-here"
os.environ["ADMIN_PASSWORD"] = "your-admin-password"
os.environ["TIMEZONE"] = "Asia/Kolkata"
os.environ["SECURE_COOKIES"] = "1"

# Sends the 6-digit codes. Required online.
os.environ["MAIL_SERVER"] = "smtp.gmail.com"
os.environ["MAIL_PORT"] = "587"
os.environ["MAIL_USERNAME"] = "your-project@gmail.com"
os.environ["MAIL_PASSWORD"] = "your-16-letter-app-password"

# Continue with Google. Leave these out to hide the button.
os.environ["GOOGLE_CLIENT_ID"] = "your-client-id"
os.environ["GOOGLE_CLIENT_SECRET"] = "your-client-secret"

from wsgi import application
```

`SECURE_COOKIES=1` means login cookies only travel over https. It also makes the Google sign-in return address use https. Keep this file private. It lives on PythonAnywhere, not in the project.

## 5. Start it and test

1. Click the green **Reload** button on the Web tab.
2. Open `https://YOUR_USERNAME.pythonanywhere.com`. Make an account with your email, type the code that arrives by email, and add a task.
3. If you set up Google, log out and try **Continue with Google**. Each design is random, so you may need more email accounts to see both.
4. Open `https://YOUR_USERNAME.pythonanywhere.com/admin` and log in with your admin password.
5. Before real testers join, open **People** on the dashboard and use **Reset study data** at the bottom (type `RESET` to confirm). It empties every table and saves a copy in `instance/backups/` first. Do not delete `study.db` by hand while the site is running: the dashboard stops loading until you press **Reload**.

If you see "Something went wrong", open the **Error log** link on the Web tab. The usual causes are a wrong folder path, a missing virtualenv, or the "Set SECRET_KEY and ADMIN_PASSWORD" message, which means step 4 still has the starting values. "Set MAIL_SERVER" means the email lines are missing. If codes do not arrive, the error log shows the mail server's reply. A wrong or spaced App Password is the usual cause.

## 6. Share it

Send testers only the main link. Never send the `/admin` link or the admin password.

A message you could send:

> Please try my school project, a to-do list: https://YOUR_USERNAME.pythonanywhere.com — sign up with your email (a code is emailed to you), pick any name, and use it for your real tasks for a week or two.

## Updating the site later

Upload the changed files over the old ones in **Files** (or upload a new zip and unzip it over the folder), then press **Reload**. The database in `instance/` is kept. New columns are added automatically on start.

## Backing up the results

In **Files**, open `Gamification_Zarar/instance/` and download `study.db`. Do this before every update and at the end of the study. The CSV buttons on `/admin` are the easiest way to get the numbers into Excel or Google Sheets.
