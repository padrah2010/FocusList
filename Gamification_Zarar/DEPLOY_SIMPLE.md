# Put FocusList online (simple version)

This puts the site on **PythonAnywhere** for free. Your laptop does **not** need to stay on. People open a link like `https://yourname.pythonanywhere.com` from any phone or laptop and join with any email address.

It takes about 30 minutes. The project needs to be on GitHub first. For every detail and option, see [DEPLOY.md](DEPLOY.md).

Wherever you see `YOURNAME`, use your PythonAnywhere username. Wherever you see `YOUR_GITHUB_NAME`, use your GitHub username.

Keep a note open while you work. Steps 1 to 3 give you values to paste in step 7.

---

## Step 1. Make two secret values

On your laptop, in PowerShell:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Copy the long line it prints into your note. This is your **secret key**.

Also choose an **admin password**. Do not use `study-admin`.

## Step 2. Set up the email that sends the codes

People get a 6-digit code by email when they sign up or forget their password. The site sends it from a Gmail account.

1. Make a new Gmail account just for the project, for example `focuslist.codes@gmail.com`. (You can use your own, but a separate one is tidier.)
2. Sign in to it and open [myaccount.google.com/security](https://myaccount.google.com/security). Turn on **2-Step Verification**.
3. Open [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords). Type `FocusList` as the name and click **Create**.
4. Google shows a 16-letter password. Copy it into your note **without the spaces**. This is the **App Password**. It is not your normal Gmail password.

Every code is sent **from this Gmail address**. The site has no other way to send codes, so this step is required.

## Step 3. Set up "Continue with Google" (optional)

Skip this step if you only want email codes. The Google button then stays hidden.

This lets people sign in with any Google account instead of waiting for a code.

1. Open [console.cloud.google.com](https://console.cloud.google.com) and sign in with your Google account.
2. At the top, click the project picker, then **New project**. Name it `FocusList` and click **Create**. Make sure it is selected.
3. Open the menu ☰ → **APIs & Services** → **OAuth consent screen**, and click **Get started**.
   - **App name:** `FocusList`. **Support email:** your email.
   - **Audience:** choose **External**, so any Google account can sign in.
   - Add your email as the contact, agree, and click **Create**.
4. Open **Audience** on the left and click **Publish app**, then **Confirm**. Without this, only people you add by hand can sign in. FocusList only asks for the email address, so Google does not need to review it.
5. Open **Clients** on the left, click **Create client**, and choose **Web application**.
6. Under **Authorised redirect URIs**, click **Add URI** and add each of these:
   - `https://YOURNAME.pythonanywhere.com/auth/google/callback`
   - `http://127.0.0.1:5000/auth/google/callback` (for testing on your laptop)
7. Click **Create**. Copy the **Client ID** and **Client secret** into your note.

## Step 4. Create a PythonAnywhere account

Go to [pythonanywhere.com](https://www.pythonanywhere.com), click **Pricing & signup**, and choose the free **Beginner** account.

## Step 5. Copy the code from GitHub

On PythonAnywhere, click **Consoles**, then **Bash**. In the black window, type each line and press Enter:

```bash
git clone https://github.com/YOUR_GITHUB_NAME/Gamification_Zarar.git
cd Gamification_Zarar
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

If the repository is private, GitHub asks for a username and password. Use your GitHub username, and a **personal access token** as the password (GitHub → Settings → Developer settings → Personal access tokens).

## Step 6. Create the web app

1. Click **Web** at the top, then **Add a new web app**, then **Next**.
2. Choose **Manual configuration** (not "Flask").
3. Choose **Python 3.12**.
4. On the page that opens, fill in:
   - **Source code:** `/home/YOURNAME/Gamification_Zarar`
   - **Virtualenv:** `/home/YOURNAME/Gamification_Zarar/venv`
   - **Force HTTPS:** turn it **on**

## Step 7. Paste the start-up file

On the same **Web** page, click the link next to **WSGI configuration file**. Delete everything in it and paste this. Change every line marked `<-`:

```python
import os
import sys

project_home = "/home/YOURNAME/Gamification_Zarar"            # <- your username
if project_home not in sys.path:
    sys.path.insert(0, project_home)

os.environ["SECRET_KEY"] = "paste-your-secret-key-here"        # <- step 1
os.environ["ADMIN_PASSWORD"] = "your-admin-password"           # <- step 1
os.environ["TIMEZONE"] = "Asia/Kolkata"
os.environ["SECURE_COOKIES"] = "1"

# Email for the 6-digit codes
os.environ["MAIL_SERVER"] = "smtp.gmail.com"
os.environ["MAIL_PORT"] = "587"
os.environ["MAIL_USERNAME"] = "focuslist.codes@gmail.com"      # <- step 2 Gmail address
os.environ["MAIL_PASSWORD"] = "abcdefghijklmnop"               # <- step 2 App Password

# Continue with Google (delete these two lines if you skipped step 3)
os.environ["GOOGLE_CLIENT_ID"] = "paste-client-id"             # <- step 3
os.environ["GOOGLE_CLIENT_SECRET"] = "paste-client-secret"     # <- step 3

from wsgi import application
```

Click **Save**. This file stays on PythonAnywhere. **Never** put these values in GitHub.

## Step 8. Start it

Go back to the **Web** tab and click the big green **Reload** button.

Open `https://YOURNAME.pythonanywhere.com`. You should see FocusList.

## Step 9. Test, then clean up

1. Click **Create a free account** and type your own email. A code should arrive in that inbox within a minute (check spam too). Finish making the account and add a task.
2. If you did step 3, log out and try **Continue with Google**.
3. Open `https://YOURNAME.pythonanywhere.com/admin` in an **incognito window** and log in with your admin password. Your account shows with its email under **People**.
4. Before real people join, go to **People**, scroll to **Reset study data**, type `RESET`, and confirm. This removes your test accounts.

## Step 10. Share it

Send people only the main link. **Never** share the `/admin` link or the admin password.

> Please try my school project, a to-do list: https://YOURNAME.pythonanywhere.com. Sign up with your email (you will get a code by email), then use it for your tasks for a week or two.

---

## Later

**Update the site after changing code.** Push your changes to GitHub from your laptop. Then, in a PythonAnywhere **Bash** console:

```bash
cd ~/Gamification_Zarar
git pull
```

Go to the **Web** tab and click **Reload**. Accounts and study data are kept.

**Keep it awake.** Every 3 months, log in to PythonAnywhere and click **Run until 3 months from today** on the Web tab. You get an email reminder.

**Download the results.** Use the CSV buttons on `/admin`, or in **Files** open `Gamification_Zarar/instance/` and download `study.db`.

## If something goes wrong

On the **Web** tab, open the **Error log** link and read the last lines.

| You see | Fix |
| --- | --- |
| `Set SECRET_KEY and ADMIN_PASSWORD` | Step 7 still has the example values. Change them and Reload. |
| `Set MAIL_SERVER, MAIL_USERNAME, and MAIL_PASSWORD` | The email lines in step 7 are missing. Add them and Reload. |
| "The email could not be sent" on the site | The Error log shows why. Usually the App Password is wrong or has spaces in it. Make a new one in step 2. |
| Codes never arrive, no error | Check the spam folder. Some school or work mail systems block outside senders: try a personal email, or ask that IT team to allow your Gmail address. |
| Google says `redirect_uri_mismatch` | The address in step 3.6 must match exactly, including `https://` and `/auth/google/callback`. |
| Google says the app is "in testing" or blocks you | Do step 3.4 (**Publish app**). |
| "Could not reach Google" | Wait and try again. If it keeps happening, check that PythonAnywhere's free plan still allows `oauth2.googleapis.com`. |
| `No module named flask` | The Virtualenv path in step 6 is wrong, or step 5's `pip install` did not run. |
| `No module named wsgi` | The `project_home` path in step 7 is wrong. Check your username and folder name. |
