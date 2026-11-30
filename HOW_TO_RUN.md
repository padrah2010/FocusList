# How to run FocusList on your laptop

This takes about 5 minutes the first time. After that, starting the site takes 2 commands.

## What you need

- A Windows laptop (Mac works too, see the note at the end)
- **Python 3.10 or newer**
- This project folder (downloaded from GitHub or unzipped)

---

## First time only

### Step 1. Check Python

Press the **Windows key**, type `PowerShell`, and open it. Then type:

```powershell
python --version
```

- You see `Python 3.10` or higher (for example `Python 3.12.10`): go to step 2.
- You see an error or the Microsoft Store opens: install Python from [python.org/downloads](https://www.python.org/downloads/). On the first installer screen, **tick "Add python.exe to PATH"**, then click Install. Close PowerShell, open a new one, and check again.

### Step 2. Open the project folder

```powershell
cd C:\Gamification_Zarar
```

If your folder is somewhere else, open it in File Explorer, click the address bar, copy the path, and type `cd ` followed by the pasted path.

### Step 3. Install Flask

```powershell
python -m pip install -r requirements.txt
```

Wait until it finishes. You only do this once.

### Step 3b. Add the email settings

Sign-up codes are always sent by real email, even on your laptop, so the site needs a mail account to send from.

1. In the project folder, copy the file `.env.example` and name the copy `.env`. In PowerShell:

   ```powershell
   copy .env.example .env
   ```

2. Open `.env` in Notepad (`notepad .env`) and fill in the Gmail address and its 16-letter **App Password**. [DEPLOY_SIMPLE.md](DEPLOY_SIMPLE.md), step 2, shows how to make one.
3. Save the file. `.env` stays on your computer and is never uploaded to GitHub.

The data is saved in a file on your laptop (`instance/study.db`). To use the online Supabase database instead, also fill in `DATABASE_URL` ([DEPLOY_SIMPLE.md](DEPLOY_SIMPLE.md), step 3).

Without this file the site still opens, but the sign-up page says email codes are not set up and nobody can make an account with an email code.

---

## Every time

### Step 4. Start the site

```powershell
cd C:\Gamification_Zarar
python app.py
```

You will see:

```text
Open http://127.0.0.1:5000
```

**Keep this window open.** Closing it stops the site.

### Step 5. Open it in your browser

Go to **[http://127.0.0.1:5000](http://127.0.0.1:5000)** (or the address the window printed, for example `:5050`).

### Step 6. Stop the site

Click the PowerShell window and press **Ctrl + C**. Your accounts and tasks stay saved.

---

## Try it out

1. Click **Create a free account** and type an email address you can open.
2. **Open that inbox** and find the email "Your FocusList sign-up code" (check spam too). Type the 6-digit code on the website. It works for 10 minutes. The account is only made once the right code is typed, so a made-up address cannot join.
3. Pick a name that other players will see (3 or more characters) and a password (6 or more), and tick the school-project box.
4. Type a task, press Enter, then tick the circle when it is done.
5. You get the **Plain** or **Game** design at random. To see the other one, open a **private / incognito window** and make another account with a different email that you can open.

Next time, log in with the **email** and password, not the name.

Forgot the password? Click **Forgot your password?** on the login page. A new code is emailed to that inbox.

## The admin dashboard

Open **[http://127.0.0.1:5000/admin](http://127.0.0.1:5000/admin)**. The password is `study-admin`.

Tip: open the admin page in a **separate browser or an incognito window**. Logging in or out as a tester in the same window also logs you out of admin.

To wipe everything and start fresh, go to **People** on the dashboard, scroll to **Reset study data**, and type `RESET`. A backup is saved first.

---

## Problems?

| What you see | What to do |
| --- | --- |
| Browser says "can't connect" | The PowerShell window must still be open and running. Run `python app.py` again. |
| `python is not recognized` | Reinstall Python and tick **Add python.exe to PATH**. Open a new PowerShell window. |
| `No module named flask` | Run step 3 again. |
| The address says `5050` | Fine. Another program is using 5000. Use the address printed. |
| "Ports 5000 and 5050 are both in use" | The site is already running in another window. Close it, then try again. |
| Admin page keeps logging you out | Use an incognito window for admin (see the tip above). |
| "Enter a full email address" | Type the whole address, like `name@gmail.com`. |
| "Email codes are not set up yet" | Do step 3b, then stop the site (Ctrl + C) and start it again. |
| "The email could not be sent" | The PowerShell window shows why. Usually the App Password in `.env` is wrong or has spaces. |
| No code arrived | Check the spam folder. Some school or work mail systems block outside senders: try a personal email, or ask that IT team to allow your Gmail address. |
| Old account will not log in | Accounts made before emails were required have no email. Make a new one. |
| No **Continue with Google** button | That is normal on a laptop. Google sign-in only appears once it is set up (see [DEPLOY_SIMPLE.md](DEPLOY_SIMPLE.md), step 7). |

## On a Mac

Use the **Terminal** app instead of PowerShell, and type `python3` instead of `python`:

```bash
cd ~/Downloads/Gamification_Zarar
python3 -m pip install -r requirements.txt
python3 app.py
```

---

Want to put the site online so classmates can use it from their own phones? See **[DEPLOY_SIMPLE.md](DEPLOY_SIMPLE.md)**.
