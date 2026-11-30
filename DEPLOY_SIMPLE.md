# Put FocusList online (simple version)

This puts the site online for free with two services:

- **Supabase** keeps the database: every account, task, and study number.
- **Vercel** runs the website. Students open a link like `https://focuslist.vercel.app` from any phone or laptop and join with any email address.

Your laptop does **not** need to stay on. It takes about 30 minutes. The project needs to be on GitHub first. A private repository is fine.

Keep a note open while you work. Steps 1 to 3 give you values to paste in step 5. Never put these values on GitHub.

(Prefer PythonAnywhere instead, with the database as a file? See [DEPLOY.md](DEPLOY.md). PythonAnywhere's free plan cannot reach Supabase, so that route keeps the SQLite file.)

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

## Step 3. Create the Supabase database

1. Open [supabase.com](https://supabase.com), click **Start your project**, and sign in with GitHub.
2. Click **New project**.
   - **Name:** `focuslist`
   - **Database password:** click **Generate a password**, then copy it into your note. Supabase does not show it again. It must contain only letters and numbers. If yours has symbols, generate another.
   - **Region:** choose **East US (North Virginia)**. Vercel runs the site there too, and the site is much faster when both are in the same place.
3. Click **Create new project** and wait about two minutes until it is ready.
4. Click **Connect** at the top of the page.
5. Choose **Transaction pooler** (not "Direct connection"). Copy the connection string. It looks like this:

   ```text
   postgresql://postgres.abcdefghijkl:[YOUR-PASSWORD]@aws-0-us-east-1.pooler.supabase.com:6543/postgres
   ```

6. In your note, replace `[YOUR-PASSWORD]` (square brackets included) with the database password from step 3.2. If the placeholder is spelled a little differently, replace whatever sits in the square brackets. This whole line is your **DATABASE_URL**.

You do not need to make any tables. FocusList makes them itself the first time it starts.

**Check it from your laptop (optional but helpful).** Paste the line into `.env` as `DATABASE_URL=...`, then run `python app.py`. In Supabase, open **Table Editor** on the left: the FocusList tables (`users`, `tasks`, and so on) appear. Your laptop now uses the online database. Empty `DATABASE_URL=` again to go back to the file on your laptop.

## Step 4. Create a Vercel account

Go to [vercel.com](https://vercel.com), click **Sign Up**, choose **Hobby** (free), and **Continue with GitHub**.

## Step 5. Import the project and add the settings

1. On the Vercel dashboard click **Add New…** → **Project**.
2. Find `Gamification_Zarar` in the list and click **Import**. If it is missing, click **Adjust GitHub App Permissions** and allow that repository.
3. Leave **Framework Preset** and the build settings as they are.
4. Open **Environment Variables** and add each of these. Use the **Key** box for the name and the **Value** box for the value:

   | Key | Value |
   | --- | --- |
   | `SECRET_KEY` | the long line from step 1 |
   | `ADMIN_PASSWORD` | your admin password from step 1 |
   | `SECURE_COOKIES` | `1` |
   | `TIMEZONE` | `Asia/Kolkata` |
   | `MAIL_SERVER` | `smtp.gmail.com` |
   | `MAIL_PORT` | `587` |
   | `MAIL_USERNAME` | the Gmail address from step 2 |
   | `MAIL_PASSWORD` | the 16-letter App Password from step 2 |
   | `DATABASE_URL` | the whole line from step 3.6 |

   Tip: you can paste several `NAME=value` lines at once into the first **Key** box and Vercel splits them up.

## Step 6. Deploy

Click **Deploy** and wait a minute. When it says **Congratulations**, click the picture of the site, or **Continue to Dashboard** and then the address under **Domains** (something like `https://gamification-zarar.vercel.app`).

You should see FocusList. Copy the address into your note.

## Step 7. Set up "Continue with Google" (optional)

Skip this step if you only want email codes. The Google button then stays hidden.

1. Open [console.cloud.google.com](https://console.cloud.google.com) and sign in with your Google account.
2. At the top, click the project picker, then **New project**. Name it `FocusList` and click **Create**. Make sure it is selected.
3. Open the menu ☰ → **APIs & Services** → **OAuth consent screen**, and click **Get started**.
   - **App name:** `FocusList`. **Support email:** your email.
   - **Audience:** choose **External**, so any Google account can sign in.
   - Add your email as the contact, agree, and click **Create**.
4. Open **Audience** on the left and click **Publish app**, then **Confirm**. Without this, only people you add by hand can sign in. FocusList only asks for the email address, so Google does not need to review it.
5. Open **Clients** on the left, click **Create client**, and choose **Web application**.
6. Under **Authorised redirect URIs**, click **Add URI** and add each of these (use your own Vercel address from step 6):
   - `https://gamification-zarar.vercel.app/auth/google/callback`
   - `http://127.0.0.1:5000/auth/google/callback` (for testing on your laptop)
7. Click **Create**. Copy the **Client ID** and **Client secret**.
8. In Vercel, open your project → **Settings** → **Environment Variables**, and add `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.
9. Settings only take effect after a new deploy: open **Deployments**, click **⋯** next to the newest one, and choose **Redeploy**.

## Step 8. Test, then clean up

1. Click **Create a free account** and type your own email. A code should arrive within a minute (check spam too). Finish making the account and add a task.
2. In Supabase, open **Table Editor** → `users`. Your account is there.
3. If you did step 7, log out and try **Continue with Google**.
4. Open your site address with `/admin` on the end in an **incognito window** and log in with your admin password. Your account shows under **People**.
5. Before real people join, go to **People**, scroll to **Reset study data**, type `RESET`, and confirm. This removes your test accounts. A copy of the old data is kept in Supabase as a schema named `backup_` plus the date.

## Step 9. Share it

Send people only the main link. **Never** share the `/admin` link or the admin password.

> Please try my school project, a to-do list: https://gamification-zarar.vercel.app. Sign up with your email (you will get a code by email), then use it for your tasks for a week or two.

---

## Later

**Update the site after changing code.** Push your changes to GitHub. Vercel sees the push and puts the new version online by itself within a minute. Accounts and study data stay in Supabase.

**Change a setting.** Vercel → project → **Settings** → **Environment Variables**. Then **Deployments** → **⋯** → **Redeploy**.

**See the data.** Supabase → **Table Editor** shows every table. For Excel, the CSV buttons on `/admin` are easier.

**Keep it awake.** Supabase's free plan pauses a project after about a week with no visits. Nothing is deleted. Open the project in Supabase and click **Restore project** if that happens. While people are using the site it stays awake.

## If something goes wrong

In Vercel, open your project → **Logs**. Reload the broken page, then read the newest red lines.

| You see | Fix |
| --- | --- |
| `Set SECRET_KEY and ADMIN_PASSWORD` | One of them is missing or still the example value. Fix it in step 5's settings and **Redeploy**. |
| `Set MAIL_SERVER, MAIL_USERNAME, and MAIL_PASSWORD` | An email setting is missing. Add it and **Redeploy**. |
| `Set DATABASE_URL` | The Supabase line is missing. Add it and **Redeploy**. |
| `password authentication failed` | The password inside `DATABASE_URL` is wrong, or the `[ ]` brackets are still there. Reset it in Supabase (**Connect** → **Reset database password**), update `DATABASE_URL`, and **Redeploy**. |
| `Network is unreachable` or `could not translate host name` | You copied the **Direct connection** string. Use the **Transaction pooler** one (port `6543`). |
| "The email could not be sent" on the site | The Logs show why. Usually the App Password is wrong or has spaces in it. Make a new one in step 2. |
| Codes never arrive, no error | Check the spam folder. Some school or work mail systems block outside senders: try a personal email, or ask that IT team to allow your Gmail address. |
| The page has no colours or layout | The `public` folder did not reach GitHub. Check that `public/static/css` is in your repository, then push again. |
| Pages are very slow | Supabase and Vercel are in different places. Vercel → **Settings** → **Functions** → **Function Region** should match your Supabase region. |
| Google says `redirect_uri_mismatch` | The address in step 7.6 must match exactly, including `https://` and `/auth/google/callback`. |
| Google says the app is "in testing" or blocks you | Do step 7.4 (**Publish app**). |
