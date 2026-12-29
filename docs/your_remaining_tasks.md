# Your remaining tasks

The code is ready to go live. What is left needs your accounts, your keys or your
approval. Do the steps **in this order**. The `free-hosting` branch
is on GitHub; nothing has been merged or deployed (updated 2026-12-29 12:29 -05:00).

Steps marked **Agent** can be handed back: ask Claude to "continue with TICKET-030"
(and so on) once the step before it is done.

| Step | Ticket | Who | Needs |
|---|---|---|---|
| 1. Accounts and key | 029 | You | An email address and your GitHub account |
| 2. Secrets | 029 | You | Step 1 |
| 3. Check team names | 030 | Agent | API key in `.env` |
| 4. Load the database | 031 | Agent, your OK | Steps 2 and 3 |
| 5. Push and merge | 032 | Agent, your OK | Steps 2 to 4 |
| 6. Deploy on Render | 033 | You, then agent | Step 5 |
| 7. Check it after a few days | 033 | You | Step 6 |

Never paste a password or key into a chat, a commit or an issue. The repository is public.

## Step 1. Create accounts (029)

**Follow [account_setup_guide.md](account_setup_guide.md)**; it walks through steps 1 and 2 click
by click. In short:

- [ ] **football-data.org**: register for the free plan and save the API key.
- [ ] **Neon**: create a free project in **AWS US East (Ohio)**, close to the Render region in
      `render.yaml`. If you prefer another region, change `region:` there **before** the
      first deploy; Render cannot change it afterwards.
- [ ] **Render**: sign up. Do not connect the repository yet.

Limits were checked in December 2026; look at them again when you sign up.

## Step 2. Enter the secrets (029)

In Neon, open **Connect**, turn **connection pooling off** and copy the string. The host
must **not** contain `-pooler`: the news job holds a lock that the pooler breaks.

- [ ] In your local `.env`, replace both placeholders:

      DATABASE_URL=<Neon direct connection string>
      FOOTBALL_DATA_API_KEY=<your key>

- [ ] In GitHub: **Settings > Secrets and variables > Actions > New repository secret**.
      Add `DATABASE_URL` and `FOOTBALL_DATA_API_KEY` with the same values.

**It worked if** GitHub lists both secrets and this command, which connects to the
database, ends without an error (an empty database prints no version):

```powershell
.venv\Scripts\python.exe -m alembic current
```

`python -m src.jobs.preflight --api-key` only checks the format; it also says
`Configuration OK` for the placeholders. The key itself is tested in step 3.

## Step 3. Check team names (030, agent)

29 names in `src/ingestion/team_names.py` were written from memory (marked `# ?`). A wrong
one stores a club twice and distorts its rating, so this comes **before** loading data.

- [ ] Agent compares every current-season club with the live API and fixes mismatches.

Eight unverified names belong to clubs playing this season, so they matter most: Coventry,
Deportivo La Coruña, Racing Santander, Como, Elversberg, Hamburg, Le Mans and Paris FC.
Old clubs the API no longer lists cannot be checked and do not block.

## Step 4. Load the database (031, agent with your OK)

This writes to your Neon database:

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
```

```powershell
.venv\Scripts\python.exe -m src.ingestion.ingest
```

**It worked if** the summary shows about 18,400 or more co.uk rows and no errors, and a
second run inserts 0. The daily job only refreshes the current season, so it cannot
replace this step.

## Step 5. Push and merge to `main` (032, agent with your OK)

- [ ] Push any newer commits on `free-hosting` and open a pull request to `main`.
- [ ] You approve and merge.

Do not merge earlier: merging starts both schedules, and they fail without the secrets.
`main` is far behind, but a trial merge had no conflicts.

- [ ] In GitHub **Actions**, run **Daily data and predictions** and **News refresh** by hand.

**It worked if** both runs are green, and running the daily job again adds no duplicate matches.

## Step 6. Deploy on Render (033)

- [ ] In Render: **New > Blueprint**, connect this repository, branch `main`. It reads
      `render.yaml` and creates `footballtrainer-api` and `footballtrainer-web`.
- [ ] Enter `DATABASE_URL` and `FOOTBALL_DATA_API_KEY` when asked.
- [ ] **Credit the data source.** football-data.org's terms ask for "Football data provided by the
      Football-Data.org API" somewhere visible on the site. It is not there yet; ask Claude to add it.
- [ ] **Compare the two addresses Render assigns with `render.yaml`.** The file assumes
      `https://footballtrainer-api.onrender.com` and `https://footballtrainer-web.onrender.com`.
      If either differs, correct `VITE_API_URL` and `CORS_ORIGINS` there and push. Otherwise
      the site could call somebody else's service.

**It worked if:**

- `<api address>/livez` answers, and `/health` shows `"status": "ok"`.
- Upcoming, My teams, a team page, Track record and News all load on the site.
- After 15 idle minutes, the first visit shows "The service is waking up" and then loads.
- Memory in Render's metrics stays under 512 MB (never measured on Linux; about 265 MB on Windows).

## Step 7. After a few days

- [ ] Neon: compute hours and data transfer are within the free plan.
- [ ] Render: bandwidth and instance hours are within the free plan.
- [ ] Track record starts filling once predicted matches have been played.

GitHub pauses schedules after 60 days without repository activity; re-enable them in the
Actions tab.

## Decisions left to you

1. **Old worktree folder.** `.claude/worktrees/agent-a85c28054c5498e53` is no longer
   tracked but is still on your disk. It is an October copy of the project plus four old
   MLflow training runs that exist nowhere in git. Delete it if you do not want those runs.
2. **Model blend (TICKET-034).** Averaging the model with its Poisson probabilities passed
   the test as written, but only on seasons its constants were tuned on. It was slightly
   worse on the holdout. The recommendation is to **leave the model alone** and compare
   again after a full season. Details: `docs/model_experiments_2026-12-28.md`.
3. **Branch `model-034`** (local and on GitHub). It holds the commits showing that the model variants were
   declared before any was scored. Keep it if you want that evidence; the report itself is
   already on `free-hosting`.
