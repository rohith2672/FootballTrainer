# FootballTrainer: features and models

Notes on branch `dev` at `a014d9e` (same code as `codex`). Metrics come from the
committed `model_registry.json` (trained 2026-10-20); tests were not re-run for
these notes.

## What it does

Predicts home win / draw / away win probabilities for football matches in the
Premier League, La Liga, Serie A, Bundesliga, Ligue 1 and Champions League.

## How data flows

    football-data.co.uk CSVs (history) ─┐
                                        ├─> PostgreSQL ─> feature engine ─> model ─> FastAPI ─> React UI
    football-data.org API (fixtures) ───┘
    BBC Sport RSS ─> news worker ─> PostgreSQL ─> /news   (never touches the model)

- `src/ingestion/`: downloads, normalises team names, upserts (safe to re-run).
- `src/features/engine.py`: one feature engine for both training and serving.
  It emits a match's features before adding any result from that day, so a match
  never sees its own day or the future.

## Product features

| Feature | What you get |
|---|---|
| Upcoming predictions | Probabilities per fixture, with league, team, date and sort filters kept in the URL |
| Explanations | Top factors: each feature is swapped for a typical value and the change in probability is measured |
| No silent fallback | A match without enough history shows "no prediction" and the reason |
| Favourite teams | Saved in the browser; used on dashboard, match cards and news |
| Team page | Elo and rank, form, home/away split, last-10 averages, rest days, next fixture, Elo history chart, head-to-head |
| Track record | Stored predictions scored against real results |
| News | BBC Sport headlines, checked hourly |
| UI | Light/dark/system theme, mobile bottom tab bar |

API: `/predict`, `/upcoming`, `/teams`, `/teams/index`, `/teams/{name}` (plus
`/matches`, `/elo-history`), `/h2h`, `/track-record`, `/news`, `/health`.

Services (docker-compose): `db`, `app`, `frontend`, `news-worker`, `mlflow`.

## Rating and goals models (inputs to the classifier)

### Elo (`src/features/elo.py`)
- One rating per team, shared across leagues and the Champions League.
- K = 14, bigger wins move ratings more, 5% pull to the league mean each season.
- Each competition learns its own home advantage (starts at 60 points).
- Promoted teams start at the average of the previous bottom three.

### Poisson / Dixon-Coles (`src/features/engine.py`)
- Each team has an attack and a defence strength, updated after every match.
- Predicts expected goals for each side, turned into outcome probabilities, with
  a correction for low scores (rho = -0.10).
- The update target is 65% goals and 35% a shots-on-target estimate.

## The 25 model features

- Elo (4): both ratings, gap with home advantage, expected home score.
- Goals model (7): expected goals (2), probabilities (3), log-odds (2).
- Form, last 5 (8): points per game, goals for and against, match count.
- Shots, last 5 (2): shots taken by each side.
- Rest (2): days since each side's last match.
- Head-to-head (2): record and number of meetings.

The engine computes 44 columns; the other 19 did not earn a place.

## Classifiers compared (`src/model/train.py`)

- Logistic regression, XGBoost, LightGBM (plain).
- The same three with sigmoid calibration.
- A stacking ensemble of the calibrated three.

Method: 8 season-by-season walk-forward folds (2017 to 2024), Optuna tuning (100
trials for the committed model; the code default is 50), recent matches weighted
more, and the lowest mean fold log-loss wins. The holdout (2025-08-15 to
2026-10-12, 2,049 matches) is used only to report.

**Selected: XGBoost** (161 trees, depth 2, learning rate 0.024).

## Results (log-loss, lower is better)

| Model or baseline | Holdout log-loss |
|---|---|
| **XGBoost (served)** | **0.9884** |
| Poisson probabilities alone | 0.9916 |
| Elo alone | 0.9932 |
| Class frequencies | 1.0712 |
| Random (1/3 each) | 1.0986 |

Walk-forward 0.9829, holdout accuracy 52.1%. Always picking the home side would
score 44.2%.

Betting odds are not a model input or a baseline (project decision).

## Limitations

- The model beats Elo alone by only 0.005.
- It never picks a draw as the most likely result.
- The Premier League holdout score did not improve in model v2 (1.0356).
- The classifier is fitted on matches up to May 2025. Ratings and form stay
  current only if match history is refreshed.
- Elo and Poisson settings were tuned on the walk-forward folds, so only the
  holdout is a fairly clean estimate (it was also checked when picking between
  two final feature sets).
- Champions League history is not in the co.uk data.
- Not verified as of the last handoff: live fixtures from football-data.org
  (no API key), live track record, Docker/nginx rebuild.

## Stale documentation

- Older sections of `CLAUDE.md` describe earlier models and a single league.
- A docstring in `src/api/serving.py` says 45 occlusions; the model has 25 features.

More detail: `docs/model_experiments_2026-10-20.md`, `docs/api_contract.md`, `MEMORY.md`.
