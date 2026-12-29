# Test report: offline run of the uncommitted `dev` tree (2026-10-15)

> **Historical snapshot.** Many defects below have since been fixed, so do not treat them as open.
> For the latest results see `docs/work_completed_2026-12-28.md`. (Note added 2026-12-29 12:29 -05:00)

Scheduled task `footballtrainer-offline-test-run`, executing the plan in
`~/.claude/plans/prepare-a-plan-to-luminous-cocoa.md` (Steps 0–7).

**Scope**
- Branch `dev` at `6172844`, plus the large uncommitted working tree, tested as-is.
- **Fully offline:** no Docker, PostgreSQL, football-data.org or `.env`.
  - `DATABASE_URL`, `TEST_DATABASE_URL` and `FOOTBALL_DATA_API_KEY` were unset at the process, User and Machine levels.
  - `MLFLOW_TRACKING_URI` pointed at a `file://` store in scratch for every pytest process.

**How it was run.** The orchestrator ran no tests itself. Five subagents did the work:
1. Setup (alone): Steps 0–1.
2. Backend: Steps 2 and 5. Ran in parallel with 3 and 4.
3. Model: Step 3.
4. Frontend: Step 6.
5. Final (alone): Step 4 plus artifact verification.

Every pytest call went through one wrapper script, which:
- unset the DB/API env vars;
- set the scratch MLflow URI and `COVERAGE_FILE`;
- wrote JUnit XML for each group.

All counts below come from parsing those XML files, not from the agents' summaries. The orchestrator re-checked each agent's claims against its logs and XML, and spot-checked the key defects in source.

Scratch root (all logs, XML, probe scripts and per-agent findings):
`C:\Users\rohit\AppData\Local\Temp\claude\C--Users-rohit-OneDrive-Desktop-projects-FootballTrainer\fc8f8b5d-e724-4659-996e-36aeacb49c65\scratchpad\`
- `setup/SETUP_FINDINGS.md`
- `backend/BACKEND_FINDINGS.md`
- `model/MODEL_FINDINGS.md`
- `frontend/FRONTEND_FINDINGS.md`
- `final/FINAL_FINDINGS.md`

---

## 1. Results by group

### Consolidated counts

| Group | Pass | Fail | Skip / not run | Notes |
|---|---:|---:|---:|---|
| Ingestion (pytest) | 108 | 0 | 14 skipped | All skips need PostgreSQL. |
| Features / leakage (pytest) | 80 | 0 | 0 | |
| API (pytest) | 63 | 0 | 1 skipped | The skip needs PostgreSQL. |
| DB (pytest `test_db`) | 0 | 0 | 3 skipped | All 3 need PostgreSQL. |
| Model training / eval (pytest) | 64 | 0 | 0 | |
| **Full suite with coverage (pytest)** | **315** | **0** | **18 skipped** | 333 collected, 0 errors, 91.3% coverage. |
| Migration: offline render with the documented `postgresql://` URL | 0 | **4** | — | P1. |
| Migration: offline render with a `postgresql+psycopg2://` URL | 4 | 0 | — | |
| Migration: ORM vs head-0003 parity | 1 | 0 | — | 0 structural mismatches. |
| Migration: real upgrade/downgrade on PostgreSQL | — | — | not run | Uncovered. |
| Frontend lint | 1 | 0 | — | 0 errors, 0 warnings. |
| Frontend build | 1 | 0 | — | |
| Frontend UI smoke (scenario × viewport cells) | 49 | 0 | 2 GAP, 6 not run, 5 n/a | See the breakdown below the table. |
| Frontend routing / accessibility spot checks | 1 | 0 | — | |
| Frontend helper assertions (Node) | 89 | 1 | — | The 1 failure is a deliberate reproduction of F2. |

UI smoke breakdown:
- 62 cells in total: 20 Upcoming scenarios and 11 Track-record scenarios, each at desktop and 375px.
- The 2 GAP cells are the `partial` scenario at both widths (F3).
- The 6 "not run" cells are desktop-only skips of states verified at 375px.

Environment (Step 1):
- Python 3.11.9 venv.
- `pip install -r requirements.txt` was a no-op: every line was "already satisfied", and the freeze of 112 packages was unchanged.
- `pip check`: no broken requirements.
- `compileall`: OK.
- `pytest --collect-only`: **333 tests, 0 collection or import errors**.
- `alembic heads`: single head **0003**; history 0001 → 0002 → 0003.

### Python test groups (run per group)

| Group | Test files | Collected | Passed | Failed | Errors | Skipped |
|---|---|---:|---:|---:|---:|---:|
| Ingestion | test_api_client, test_seasons, test_team_names, test_csv_history, test_upsert, test_ingest | 122 | 108 | 0 | 0 | 14 |
| Features / leakage | test_form, test_h2h, test_build_dataset, test_elo, test_features_engine, test_features_e2e | 80 | 80 | 0 | 0 | 0 |
| API | test_api, test_api_serving, test_api_track_record, test_api_upcoming, test_api_store | 64 | 63 | 0 | 0 | 1 |
| DB | test_db | 3 | 0 | 0 | 0 | 3 |
| Model training / eval | test_baselines, test_wrappers, test_walk_forward_splits, test_train_baseline, test_train_xgb, test_evaluate_model, test_train_pipeline | 64 | 64 | 0 | 0 | 0 |
| **Total (per-group runs)** | 25 files | **333** | **315** | **0** | **0** | **18** |

- Every test file belongs to exactly one group.
- The totals equal the 315 passed / 18 skipped recorded in `MEMORY.md`.

**All 18 skips are PostgreSQL-gated and are UNCOVERED in this run:**
- `test_upsert`: 8 tests, skip reason "TEST_DATABASE_URL not set".
- `test_ingest`: 6 tests, same reason.
- `test_api_store::test_pg_persist_upsert_and_settlement`: 1 test, same reason.
- `test_db`: 3 tests, skip reason "PostgreSQL not reachable". That reason is misleading; see T1.

Extra API runs (Step 2a), both **63 passed, 1 skipped**:
- An isolation rerun with `BEST_MODEL_PATH` and `REGISTRY_PATH` pointed at non-existent paths.
- A rerun with INFO logging. Every API model load in it was either the synthetic test model or an intended failure; the real `lgbm@6172844` model never loaded.

### Full-suite run with coverage (Step 4)

Command: `pytest -q --cov=src --cov-report=term-missing --durations=15`, run alone after all other agents had finished.

**333 collected: 315 passed, 0 failed, 0 errors, 18 skipped. Exit 0, 89.6 s.**
- This is identical to the per-group totals, and every per-file count matches collection.
- No test failed only in the full run, so there is no sign of order dependence.
- Skips: 15 "TEST_DATABASE_URL not set" and 3 "PostgreSQL not reachable".

Slowest tests:

| Time | Test |
|---|---|
| 10.97 s | `test_training_is_deterministic` |
| 10.54 s | `test_main_writes_only_to_redirected_paths` |
| 10.28 s | `test_end_to_end_season_mode` |
| 9.62 s | the CLI fresh-process pickle test (its timeout is 600 s) |

**Coverage: 91.3% overall** (2624 statements, 228 missed).

| Package | Coverage |
|---|---:|
| `src/api` | 94.0% |
| `src/features` | 95.8% |
| `src/ingestion` | 82.9% |
| `src/model` | 92.7% |
| `src/database.py` | 63.6% |
| `src/models.py` | 98.0% |

Low-coverage files:

| File | Coverage | What is missed |
|---|---:|---|
| `src/ingestion/refresh.py` | **0%** | No test imports it. It is testable offline by monkeypatching `ingest_couk` and `ingest_fdorg`. |
| `src/database.py` | 63.6% | `get_db` never runs, because every test overrides it. Engine creation is skipped when `DATABASE_URL` is unset, which is also why P1 goes unseen. |
| `src/ingestion/ingest.py` | 72.2% | DB-only: `ingest_matches` and `ingest_teams`. **Untested, not DB-bound:** `ingest_fdorg`, the `_session_scope` error and rollback paths, the `_parse_result` "A"/None branches, and the unmapped-name warning. |
| `src/ingestion/upsert.py` | 80.0% | DB-only: the `upsert_teams` body and the rescheduled-row move. Lines 75 and 78 are untested logic. The statement `upsert_teams` builds could be checked offline with a stub session. |
| `src/api/store.py` | 82.9% | DB-only: `class_counts_before`. `load_history` and `list_team_names` are mocked everywhere, so they have **no** test even with PostgreSQL. The ping "ok" and timeout branches are untested. |

Well-covered files:
- `src/api/main.py`: 98.5%. On `/upcoming` it misses only line 286 (the empty-result `[]`); lines 61 and 124 are also missed.
- `src/api/track_record.py`: 97.1%.
- `src/model/train.py`: 91.9%. Lines 804-814 show as missed only because the CLI subprocess they run in is not measured.

### Migration (Step 5, offline `--sql` only)

| Check | Result |
|---|---|
| `alembic upgrade head --sql` with the documented `postgresql://` URL | **FAIL**: `ModuleNotFoundError: No module named 'psycopg'` (product defect P1) |
| Same 4 commands (`upgrade head`, `upgrade 0001:0003`, `downgrade 0003:0001`, `downgrade 0003:base`) with `postgresql+psycopg2://` | PASS: renders 119 / 89 / 44 / 52 lines of DDL |
| ORM (`src/models.py`) vs rendered head-0003 schema | **0 structural mismatches** across `matches` (21 columns), `predictions` (13) and `teams` (3). See the detail list below. |
| Real upgrade/downgrade against PostgreSQL | **UNCOVERED** |

The parity check confirmed:
- types, nullability and defaults match;
- the natural-key, provider-id and prediction unique constraints match, as does `ix_predictions_kickoff`;
- the `ON CONFLICT` targets in `upsert.py` and `store.py` match the constraints;
- the only difference is one constraint name (P7).

### Frontend (Step 6)

| Check | Result |
|---|---|
| `npm ls --depth=0` | OK, so `npm ci` was not run. |
| `npm run lint` | **PASS**: 0 errors, 0 warnings. |
| `npm run build` | **PASS**: no warnings. JS bundle 231.46 kB (71.61 kB gzip), CSS 23.56 kB. The rebuilt `dist/` is byte-identical to before. |
| UI smoke test: built-in browser, Vite dev server, Node stub API covering 11 `/upcoming` and 9 `/track-record` scenarios | 49 cells PASS, 0 FAIL, 2 GAP, 6 not run, 5 n/a, at desktop (1024×768) and 375px. The GAP is the `partial` scenario at both widths: the `X-Partial-Failure` header is ignored (F3). Details below the table. |
| Helper logic (`lib/*.js`, `api.js`) via Node assertions | 89 of 90 pass. The one failure deliberately reproduces F2. |

What the UI smoke test covered:
- league grouping and selection, accent-insensitive search, date filters, sort, refresh;
- explanation panels, hash routing, and the track-record chart, including null weeks;
- all error-copy states, the loading state, and the stale-data banner;
- no horizontal scroll at 375px;
- no JS errors or React warnings in the console.

Two limits on that coverage:
- In the `partial` scenario the page rendered, but the failed leagues silently disappeared (F3).
- Some track-record error states and the stale banner were checked at 375px only; desktop is "not run" for those cells.

Plan Step 6.4's "known issue" is now **fixed**:
- no-prediction and legacy-placeholder fixtures render without probabilities;
- they are excluded from the aggregate stats, and all per-league numbers were verified.

---

## 2. Failures and defects

**No test failed or errored.** The defects below came from probes, isolation reruns and code inspection by the agents. The orchestrator spot-checked the key ones in source. **No fix was applied**; each row gives a proposed fix.

Frontend defects F1–F10 here are D1–D10 in `frontend/FRONTEND_FINDINGS.md`.

### Product defects

| # | Severity | Area | Finding and root cause | Proposed fix |
|---|---|---|---|---|
| P1 | **High** | Dependencies / DB | The venv has **SQLAlchemy 2.1.4**: `requirements.txt` only says `sqlalchemy>=2.0`, and this version was already installed before this run. In 2.1 a bare `postgresql://` URL selects the **psycopg v3** driver, but only `psycopg2-binary` is installed. **Demonstrated:** with the URL scheme used in `.env.example:1`, `docker-compose.yml:40` and `README.md:93`, `import src.database` and every `alembic ... --sql` fail with `ModuleNotFoundError: No module named 'psycopg'`. **Inferred, not run:** API startup with a DB configured, the Docker entrypoint's `alembic upgrade head` (the image installs unpinned requirements), DB-backed ingest/build, and the PG test fixtures would all fail the same way. A `.env` with a `postgresql://` URL would break collection of every test that imports `src.database`. Offline runs hide this because `create_engine` is never called. | Pin `sqlalchemy>=2.0,<2.1`, **or** add `psycopg[binary]`, **or** switch the URLs and docs to `postgresql+psycopg2://`. Add a test that imports `src.database` with a dummy `postgresql://` URL. |
| P2 | Medium | `/upcoming` latency | `api_client._get` sleeps for `Retry-After` (default 60 s) inside the request thread, including after the final attempt, where the sleep achieves nothing (`api_client.py:61-62`). `_wait_for_rate_limit` sleeps while holding the global `_lock` (`api_client.py:30-39`). Failed leagues are not cached, so every request during an outage refetches them. Probe with fake sleeps: one throttled league holds the request for about 90 s. A second request is estimated at about 2.5 min (inferred from the requested sleeps, not measured). An HTTP-date `Retry-After` raises `ValueError`. | Fail fast inside a request or serve the stale cache; release the lock before sleeping; skip the sleep on the last attempt; add a short negative cache; parse HTTP-date `Retry-After`. |
| P3 | Low | API error handling | A DB error after configuration (for example `OperationalError` from `store.load_history`) returns a plain-text **500** from `/upcoming`, after the upstream calls have already been spent. `/predict`, `/teams` and `/track-record` use the same unguarded pattern. | Add an exception handler that maps `SQLAlchemyError` to 503 JSON with a `detail`. |
| P4 | Low | API contract | `/health` reporting `db:"unconfigured"` with `status:"degraded"` (the actual offline value) is not in `docs/api_contract.md` and has no endpoint-level test. An inverted `date_from > date_to` returns 200 `[]` instead of 422. A fixture with no `status` is treated as upcoming. | Document and test these, and validate the inputs. |
| P5 | Low | Model | The shipped `calibrated_*` and `ensemble` models swap in base models refit on all dev data under calibrators and a meta-learner fitted to different base models (`train.py:434-450`). The documented design is tested, but the object shipped is not the one scored in walk-forward. Holdout numbers do score the shipped object. | Refit the calibrators and meta-learner on the refit bases (trailing slice), or record the trade-off in the registry. |
| P6 | Low | Model | Selection is never compared against the uniform or class-prior baselines. With tiny tuning budgets on synthetic data it picked models worse than uniform. On real data the chosen LightGBM (0.994) beats uniform. | Warn, or flag it in the registry, when the selected model's walk-forward log-loss is not below the baselines. |
| P7 | Low | Schema | The `teams.name` unique constraint is unnamed in the ORM (Postgres calls it `teams_name_key`), while migration 0001 names it `uq_teams_name`, so autogenerate would report drift. The PG test fixture builds its schema with `create_all`, so the migrations are never exercised by tests. | `UniqueConstraint("name", name="uq_teams_name")`, plus a PG test that runs `alembic upgrade head` and `downgrade base`. |
| F1 | Medium | Frontend copy | Every 502, 503 and 504 is shown as "service is up but couldn't get fixtures from the data provider… temporary" (`frontend/src/api.js:47-48`, `107`). The backend also returns 503 for "Model not loaded" (`main.py:73`), a missing API key (`main.py:270`) and a missing DB (`main.py:61`). nginx returns 502/504 when the app container is down. The JSON `detail` is discarded. | Read `detail` into `ApiError`, map the configuration cases to their own copy, and use neutral copy for 502/504. |
| F2 | Low | Frontend copy | The track-record page shows "371 **matchs** with odds" (`TrackRecord.jsx:22` naive `plural`, used at `:51`). | Give `plural` an explicit plural form. |
| F3 | Low/Med | Frontend | The `X-Partial-Failure` header is ignored (`api.js:64-70`). Leagues that failed upstream vanish without notice. | Return `{fixtures, partialFailure}` and show an inline notice with Retry. |
| F4–F10 | Cosmetic | Frontend | See the list below the table. | Details in `frontend/FRONTEND_FINDINGS.md` §5. |
| I1 | Low | Infra | `frontend/Dockerfile` uses `node:20-alpine`. Node 20 reached end-of-life on 2026-04-30, and Vite 8 needs ≥20.19. | `node:22-alpine` or `node:24-alpine`. |

Cosmetic frontend defects F4–F10:
- F4: chip percentages can sum to 101%.
- F5: opening a panel stretches the neighbouring card (`index.css:480`).
- F6: on Windows, mobile league pills show only "ES/IT/DE" letters or a black flag.
- F7: "last — (home)" copy for teams with no history (`explain.js:85-91`).
- F8: the confidence sort is per league in "All".
- F9: the stale banner can be off-screen on mobile.
- F10: a null `home_team` can throw in the sort (`matches.js:147`), and there is no React error boundary.

### Test defects and test gaps

| # | Severity | Finding | Proposed fix |
|---|---|---|---|
| T1 | Medium | `tests/test_db.py` breaks the isolated-test-DB rule. It uses the application `DATABASE_URL`, which `load_dotenv()` also picks up from `.env`. `test_session_roundtrip` commits and then deletes `Team("Test FC")` in the real `teams` table. `db_reachable()` connects at **collection** time with no timeout. Offline, the skip reason says "not reachable" when the real cause is that `DATABASE_URL` is unset. | Move the file onto `_pgtest.db_session` (`TEST_DATABASE_URL`, isolated schema); check lazily with `connect_timeout`. |
| T2 | Low | `test_importance_for_each_model_type` accepts the permutation fallback for every model type (`test_evaluate_model.py:38`), so a broken SHAP path cannot fail it. `calibrated_lgbm` is missing from the list. Today all 7 types use real SHAP: Tree, Linear or Kernel. | Add `calibrated_lgbm`; assert `fallback_reason is None`. |
| T3 | Low | `test_calibration_and_stacking_use_disjoint_slices` checks only that the slices are disjoint, not which slice each stage is fitted on. | Spy on `fit_plain`, `calibrate_model` and `fit_ensemble` inputs. |
| T4 | Low | The "selection ignores holdout" assertion is circular (`test_train_pipeline.py:51-53`). A scratch perturbation test confirmed the behaviour: scrambling the holdout changed only the holdout score. | Add the holdout-perturbation test (template `model/scripts/holdout_perturb.py`, about 22 s). |
| T5 | Low | The CLI fresh-process pickle test loads only 2 of 5 pickles and byte-checks only `ensemble.pkl` for `__main__`. A scratch check found that all 5 load and predict in a fresh `-I` interpreter, with no `__main__` globals. | Loop over all 5 pickles with a recording `find_class`. |
| T6 | Low | MLflow errors are swallowed (`train.py:790-793`), and the test only checks that the `mlruns` dir exists. `_jsonable` maps NaN to null (`train.py:589-591`), so the registry `parse_constant` NaN guard can never fire. | Query the run with `MlflowClient`; assert `isfinite` on every candidate's log-loss. |
| T7 | Low | Legacy `src/features/form.py` and `h2h.py` are not used by `src`, but are still tested (32 tests). They leak with unsorted or same-day input, and their tests don't check that. The production engine is clean (see §4). | Delete or mark them legacy, or add sorting, day batching and tests. |
| T8 | Info | Cosmetic sklearn feature-name warning in `test_train_baseline.py:62,76`, and a `StarletteDeprecationWarning` (httpx with TestClient). | Pass numpy arrays; track the starlette/httpx2 change. |

---

## 3. Coverage gaps (not exercised in this run)

- **PostgreSQL:**
  - the 18 skipped tests: upsert idempotency, merges and sequences; ingest into the DB; `persist_predictions` ON CONFLICT and settlement; `test_db`;
  - `store.load_history`, `list_team_names` and `fetch_settled` SQL (the endpoint tests monkeypatch them);
  - a real `alembic upgrade`/`downgrade`, including 0002's lossy duplicate `DELETE` and its `DO $$` sequence block.
- **Live football-data.org:** response shape, the `SCHEDULED,TIMED` filter, real 429/403 behaviour, canonical team names (`# ?` entries in `team_names.py`), and CL linking.
- **`src/ingestion/refresh.py`:** no test in `tests/` references it.
- **The `/upcoming` 429 and rate-limit latency path:** only probed with fake sleeps.
- **Docker / nginx runtime:** `docker-compose up`, `entrypoint.sh`, the nginx `/api` proxy and SPA fallback (static review only), and the production bundle served over HTTP. P1 implies the stack would currently fail.
- **Frontend:**
  - **no automated tests at all**; the roughly 90 helper assertions live only in scratch;
  - only Chromium, en-US and America/New_York were tested in the browser;
  - the browser pane was hidden, so visual checks were limited;
  - the stub was built from `docs/api_contract.md` and not compared with live FastAPI output.
- **`python -m src.model.evaluate` CLI:** untested. It always writes to `data/processed/`.

---

## 4. Verified properties (selected)

- **No leakage in the production feature engine** (`src/features/engine.py`).
  - The engine batches results by UTC calendar day. `test_future_result_does_not_change_earlier_or_same_day_rows` mutates a result and asserts that all 37 features of every row up to **and including** that day stay identical, and that later rows do change.
  - Agent probes found no leakage when changing shots-on-target, a CL result, or a kickoff time.
- **Walk-forward splits are chronological**, with a runtime guard in `make_splits`. The holdout is untouched by tuning, selection and refit (behaviourally confirmed).
- **API tests are isolated from the real artifacts.** They pass with `BEST_MODEL_PATH`/`REGISTRY_PATH` pointed at non-existent files. An audit hook recorded 0 reads of `data/`, `src/model/artifacts`, `mlflow.db` or `mlruns` across the 269 backend tests, with a positive control showing the hook works.
- **No test depends on gitignored local data** (`data/raw/couk`, `features.csv`, pickles), so the suite should behave the same on a clean checkout.
- **Pickles load in a fresh process.** All 5 CLI pickles, including the wrapper classes, load and predict in a fresh `-I` interpreter with no `__main__` globals.
- **The real model artifact is consistent with the registry.** `src/model/artifacts/best_model.pkl` (read-only) is LightGBM with 37 features equal to `FEATURE_COLS`. Its recomputed holdout log-loss of **0.994237** equals the registry exactly, on 2049 holdout rows.
- **`evaluate.py` handles non-tree winners.** It does not call `TreeExplainer` unconditionally: LR uses LinearExplainer and the ensemble KernelExplainer. `evaluate.main` ran end-to-end for all 7 model types.

### Plan expectations that no longer hold

The plan predates the latest work. These expectations were tested, and each is now false:
- **The plan expected an empty venv.** It is populated.
- **The plan expected missing pickles and a `FileNotFoundError` in the API tests.** The pickles exist, and `load_model_state` never raises: a missing model gives 503.
- **The plan expected `test_health_returns_200` to check a `log_loss` key.** That test is gone, and `TestHealth::test_ok` asserts the v2 payload.
- **The plan expected `/upcoming` to have no tests.** It has 20.
- **The plan expected a silent 0.33/0.34/0.33 fallback.** It is now `prediction_available=false` with a reason, and a test asserts the triple never appears.
- **The plan expected alembic head 0002.** The head is 0003.
- **The plan expected `evaluate.py` to always use TreeExplainer.** It no longer does.

---

## 5. Tracked-artifact integrity

**No tracked or protected artifact changed, and no restore was needed or performed.**

Checks were run after every test group by each agent, again by the final agent after the full suite, and once more by the orchestrator at the end:

| Check | Result |
|---|---|
| sha256 of the 74 protected files (`mlflow.db`, `src/model/artifacts/*` including the user's real `best_model.pkl` and the uncommitted `model_registry.json`, `data/processed/*`, `data/raw/couk/*`) vs the Step 0 manifest | **74/74 unchanged** |
| `git hash-object mlflow.db src/model/artifacts/model_registry.json` | `7cc5ba98…` and `151cbb18…`, identical to before |
| `git status --short` vs before | Identical except for **this report file** (`?? TEST_REPORT_2026-10-15.md`), the one deliverable the task asks for |
| `git diff --stat` (25 files, +4414/−1680) and the ignored-file set (16 entries) | Identical |
| Repo files newer than the run's start marker | Only `frontend/dist/*` (an allowed rebuild, byte-identical content) and this report |
| Repo `mlruns/`, stray `.coverage`, `__pycache__`, `*.db` | `mlruns/` still holds its 2 original files; no stray files |
| Backup copies (`scratchpad/backup/`) | 74/74 verified, still available |

---

## 6. Deviations and notes

- **Restore method.** The task said to restore changed artifacts with `git checkout -- <file>`. That is unsafe here:
  - `model_registry.json` has uncommitted changes, so checkout would revert it to `6172844`;
  - the pickles and `data/processed/*` are gitignored and cannot be restored by git at all.

  So Step 0 instead copied 74 files into `scratchpad/backup/`, each with a verified sha256: `mlflow.db`, all of `src/model/artifacts/`, `data/processed/` and `data/raw/couk/`. The plan was to restore from those copies if anything changed.
- **MLflow file store.** MLflow 3.17.1 refuses `file://` stores unless opted in, so the wrapper also exports `MLFLOW_ALLOW_FILE_STORE=true`, the same as the project's own `tests/helpers_model.py`.
- **Migration render.** The offline render with the documented URL scheme failed (P1). The SQL was then rendered with a `postgresql+psycopg2://` dummy URL.
- **Vite cache.** The frontend agent deleted `frontend/node_modules/.vite/` and `.vite-temp/`.
  - The agent reports that the dev server created both during this run, at 03:12.
  - The setup snapshot excluded `node_modules`, so this could not be confirmed independently.
  - It is a regenerable cache either way.
  - This was outside the brief's allowed repo writes, so it is noted here.
- **`frontend/dist`** was rebuilt, which the task allows. Its content is byte-identical to before.
- **`MEMORY.md` was not updated.** The task forbids documentation edits.

---

## Summary

**Offline results:**
- **Python suite:** 333 tests, **315 passed, 0 failed, 18 skipped**. All 18 skips need PostgreSQL. Coverage is **91.3%**.
- **Frontend:** lint passes with 0 errors and 0 warnings, and the build succeeds.
- **Browser smoke test** against a stub API: 49 cells passed and none failed, at desktop and 375px. The `partial` scenario is a GAP at both widths (F3), and 6 desktop cells were not run.
- **Migrations:** they render offline, and the head-0003 schema matches the ORM, but only with a `postgresql+psycopg2://` URL.
- **Artifacts:** none of the 74 protected files changed.

**Most important finding (P1, high).** The installed SQLAlchemy 2.1.4 maps the project's documented `postgresql://` URLs to psycopg v3, which is not installed.
- Demonstrated: `import src.database` and alembic fail with `ModuleNotFoundError: psycopg`.
- Inferred, not run: API startup with a DB configured and the Docker stack would fail the same way.
- The offline suite cannot see this, because `DATABASE_URL` is unset.
- Fix: pin `sqlalchemy<2.1`, or add `psycopg[binary]`, or use `postgresql+psycopg2://`.

**Next most important:**
- **P2:** `/upcoming` can block for minutes under upstream throttling.
- **T1:** `test_db.py` would write to whatever DB `.env` points at.
- **F1:** the UI shows every 502/503/504 as a "temporary data provider" problem, even when the cause is configuration.
- **F3:** leagues that fail upstream disappear without notice.
- **Coverage:** `refresh.py` has 0% coverage, and there are no automated frontend tests.

**Untested in this run:** all PostgreSQL behaviour (18 tests plus the real migrations), live football-data.org, and Docker/nginx.

**Fixes:** none were applied. Each finding above has a proposed fix.
