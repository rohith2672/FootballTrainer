# Setting up your accounts, step by step

This covers steps 1 and 2 of [your_remaining_tasks.md](your_remaining_tasks.md). You will
make three free accounts, then save two values where the project can find them.

| Account | What it does for you | What you take away |
|---|---|---|
| football-data.org | Supplies fixtures and results | An API key |
| Neon | Stores the data | A database address |
| Render | Runs the website | Nothing yet, just the account |

You already have the fourth one, GitHub.

**Keep these safe.** The API key and database address work like passwords. Save them in a
password manager. Never put them in a chat, an email, a screenshot or a file you commit:
this project is public on GitHub.

Checked on 28 December 2026. Buttons may move or be renamed; look for the closest match.

---

## Part 1. football-data.org (API key)

1. Open <https://www.football-data.org/client/register>.
2. Fill in your first name and email.
3. The question "Choose ur weapon if you like to" only asks which programming language you
   use. Pick **Python**, or leave it as it is.
4. Read the terms, tick **I accept the terms and conditions**, and click **Create account**.
5. Look for your API key on the screen and in your email, including spam. It is a long
   string of letters and numbers, also called a token.
6. Save it in your password manager as "football-data key".

**No key?** Use the **Resend it** link next to "Forgot your token?" on the same page.

You want the **free** plan. It includes all six competitions this project uses and allows
10 requests a minute.

---

## Part 2. Neon (database)

### Create the account and project

1. Open <https://console.neon.tech/signup> and sign up. If GitHub is offered, it is the
   easiest choice.
2. If you are asked to pick a plan, choose **Free**.
3. Create a project. If you are not asked, click **New Project**.
   - **Name:** `footballtrainer`
   - **Region:** **AWS US East (Ohio)**. This matters: the website will run in Ohio too,
     and a project's region is best chosen correctly at the start.
   - Leave everything else as it is.

### Copy the database address

4. Open the project and click **Connect**. A window called **Connect to your branch** opens.
5. Turn **Connection pooling OFF**. It is on by default.
6. Copy the connection string. It looks like this (made-up example):

       postgresql://alex:AbC123@ep-cool-name-a1b2c3d4.us-east-2.aws.neon.tech/neondb?sslmode=require

7. **Check it does not contain `-pooler`.** If it does, go back to point 5.
8. If the password shows as `****`, reveal it before copying, so you get the real one.
9. Save it in your password manager as "Neon database address".

---

## Part 3. Render (website)

1. Open <https://dashboard.render.com/register>.
2. Click **GitHub** and approve the sign-in. Signing up this way makes connecting the
   project easier later.
3. If you are asked to name a workspace, use any name. If asked for a plan, choose the free one.
4. **Stop there.** Do not create a service or connect the project yet. That comes after
   the database is loaded and the code is merged.

Render says its free services need no payment method. If any of the three sites insists on a
card, stop and check that you are on the free plan.

---

## Part 4. Save the two values on your computer

1. Open the file named `.env` in the `FootballTrainer` folder:

   ```powershell
   notepad .env
   ```

2. Find these two lines and replace everything after the `=`:

       DATABASE_URL=paste the Neon database address here
       FOOTBALL_DATA_API_KEY=paste the football-data key here

   Do not add spaces or quotation marks. Leave the other lines alone.
3. Save and close.

`.env` stays on your computer; the project is set up so git ignores it.

**Check the database address works:**

```powershell
.venv\Scripts\python.exe -m alembic current
```

It is fine if a few `INFO` lines appear and nothing else. An error means the address is wrong:
copy it from Neon again.

---

## Part 5. Save the same two values in GitHub

GitHub needs its own copy for the daily jobs.

1. Open <https://github.com/rohith2672/FootballTrainer>.
2. Click **Settings** under the project name.
3. In the left menu, click **Secrets and variables**, then **Actions**.
4. On the **Secrets** tab, click **New repository secret**.
5. In **Name**, type `DATABASE_URL`. In **Secret**, paste the Neon database address.
   Click **Add secret**.
6. Click **New repository secret** again. In **Name**, type `FOOTBALL_DATA_API_KEY`. In
   **Secret**, paste the football-data key. Click **Add secret**.

Use **Secrets**, not **Variables**: variables are not hidden. GitHub never shows a secret
again after you save it, which is normal.

---

## Finished?

- [ ] football-data key saved
- [ ] Neon project created in Ohio, and its address has no `-pooler`
- [ ] Render account created, with nothing connected yet
- [ ] Both values in `.env`, and the check command gives no error
- [ ] Both names listed under GitHub's Actions secrets

Then tell Claude: **"The accounts are ready, continue with TICKET-030."** Do not send the key
or the address; Claude can use them from `.env`.

## If something goes wrong

| Problem | What to do |
|---|---|
| "password authentication failed" | Copy the address from Neon again, with the real password showing |
| "could not translate host name" | Part of the address is missing; copy the whole line |
| No **Settings** tab in GitHub | Sign in as `rohith2672`, or look under the **More** menu |
| You shared a key or address by accident | Reset the password in Neon, or contact football-data.org for a new key. Then update `.env` and GitHub |
