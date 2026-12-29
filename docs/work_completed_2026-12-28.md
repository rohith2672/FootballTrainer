# Work completed, 2026-12-28

Tickets 023-028, 034 and 035, on branch `free-hosting`. The branch is on GitHub; nothing
was merged or deployed (updated 2026-12-29 12:29 -05:00). What is left for you: [your_remaining_tasks.md](your_remaining_tasks.md).

| Ticket | Commit | Result |
|---|---|---|
| 023 Clean up the branch | `a0f0379` | 131 files of an old agent worktree are no longer tracked; the folder is still on disk |
| 024 Backend defects | `028ba67` | See below |
| 025 Frontend resilience | `7c505a7` | See below |
| 026 Small backlog | `55e3054` | See below |
| 027 Render blueprint | `21c1d70` | `render.yaml` and a hosting section in the README |
| 028 PostgreSQL rehearsal | no code change | See "What was tested" |
| 034 Model experiment | `112581b` | Nothing adopted; served model unchanged |
| 035 Handoff | the commit adding this file | These documents |

## What changed

**Backend (024)**
- Web requests no longer sleep on football-data.org's rate limit. Each league gets one
  attempt, and a failed league is not retried for 30 seconds. Scheduled jobs still wait and retry.
- The rate limiter no longer sleeps while holding its lock. `Retry-After` dates are understood.
- Database failures return a generic 503 instead of a 500; details go only to the log.
- `/upcoming` rejects `date_from` later than `date_to` with 422.

**Frontend (025)**
- A notice names the leagues that could not be loaded, with Retry. They used to vanish silently.
- After 5 seconds, a slow first load explains that the service is waking up.
- A crash shows a message on that page only; the menu and other pages keep working.

**Backlog (026)**
- `/teams/index` has a `current` flag. The team picker lists other clubs last, tagged "Not in
  a top-5 league".
- The unique constraint on `teams` has the same name in the models and the migrations. A new test
  runs the migrations up, down and up, and checks that they match the models.
- Node 24 in `frontend/Dockerfile`; unused `form.py`, `h2h.py` and their tests removed, with one
  extra no-leakage test on the real feature engine.

**Model (034)**
- A Premier League specialist, per-league calibration and draw-aware calibration did not help.
- A 50/50 blend with the Poisson probabilities scored 0.98071 against 0.98292 in walk-forward, but
  only on seasons its constants were tuned on, and 0.98921 against 0.98835 on the holdout. Not adopted.
- On 446 matches the model had never seen (16 October to 21 December 2026) it scored 0.9806 log-loss
  and 53.6% accuracy. Elo scored 0.9840; that lead is within noise.
- Report: [model_experiments_2026-12-28.md](model_experiments_2026-12-28.md).

## What was tested

- **Backend:** 523 passed, 0 failed, 0 skipped, including every PostgreSQL test (PostgreSQL 18).
- **Frontend:** 120 tests passed; lint and build clean.
- **Rehearsal on an empty database:** migrations up, down and up; 18,437 matches loaded and 0 inserted
  by a second load; the news job stored 77 real headlines and skipped the repeat run.
- **Browser**, using the real API and database with only football-data.org faked: the failed-league
  notice and team picker at 375 px dark and 1100 px light; the waking note and crash page at 375 px
  dark; Retry, recovery after a crash, and the unreachable-API message by reading the page.
- **`current` flag on real data:** exactly 20, 20, 20, 18 and 18 clubs in the five leagues.

## Not verified

- Any live football-data.org call: fixtures, club names and Champions League data (no API key).
- `render.yaml` on Render; it was only parsed and checked against Render's documentation.
- Docker images, including Node 24 and the 512 MB limit (Docker was not running).
- The GitHub Actions workflows, which only run from `main`.
- The live track record with settled predictions, and a screen reader.

## Known limits

- If a refresh partly fails, fixtures already on screen for the failed league disappear, although the
  notice names it.
- Around the start of a season, `current` can lag until promoted clubs have played.
- A web request can still wait up to 10 seconds if football-data.org hangs.
- The model still never picks a draw as the most likely result.
