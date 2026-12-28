# Model experiments, 2026-12-28 (TICKET-034)

**Decision: nothing adopted; the served model is unchanged.** Premier League
specialists and calibration did not help. The 50/50 blend with the Poisson
probabilities (D1, D2) passes the walk-forward gate as written, but only group D
passes, its constants were tuned on the same folds, and it was not better on the
already-seen holdout. The ticket's own gate would accept D1. The extra condition
that rejects a pass coming only from group D is stricter than the ticket; it was
added in the amendment below, before scoring.

The two "pre-declared" sections below were committed before any variant was
scored (`14c6a14`, amended in `228751a`) and are unchanged.

## Pre-declared variants

Base `G` = served XGBoost (25 features, committed hyperparameters). 8 season
folds (2017..2024), `train.make_splits`. Nothing below is tuned on its results.

A. Premier League specialist (only PL rows change)
- A1 PL-only XGBoost, same hyperparameters
- A2 PL-only logistic regression, committed C and decay
- A3 XGBoost on all leagues with PL rows weighted x3, used for PL only
- A4 geometric 50/50 blend of G and A1

Calibrators act on G's log-probabilities and are fitted by penalised maximum
likelihood on the out-of-fold predictions of EARLIER folds only (fold 2017 has
none, so it stays at the identity: difference 0). Gaussian priors, fixed in
advance: sd 0.10 around the identity for global parameters, sd 0.05 around the
global value for per-league parameters.

B. Per-league calibration
- B0 global temperature (control)
- B1 per-league temperature
- B2 per-league vector scaling (class scales + home/draw offsets)

C. Draw-aware calibration
- C1 global draw logit offset
- C2 global vector scaling
- C3 per-league draw offset
- C4 draw offset + slope on closeness, |log(p_home/p_away)|

D. Blend with the `pois_*` probabilities
- D1 geometric 50/50 of G and Poisson
- D2 geometric blend, weight fitted on earlier folds (prior: 0.5, sd 0.25;
  fold 2017 uses 0.5)

## Pre-declared decision rule

Mean of the 8 fold log-losses. Paired bootstrap of the row differences,
resampling match-days within folds, 10,000 draws. Adopt only if the 95% interval
excludes zero, the mean is below 0.98292, at least 5 of 8 folds improve, and no
league is clearly worse (its mean difference above +0.003, or its own 95%
interval entirely above zero). Known bias, stated now: the Poisson constants
were tuned on these same folds, so group D is flattered by walk-forward. A D
variant that passes is therefore not clean evidence by itself.

### Amendment (before scoring)

- Every variant is also reported on folds 2018-2024: in fold 2017 the model has
  one season of training data, unlike the served model. If a pass disappears
  without 2017, or comes only from group D, it is reported as "passes the gate
  as written, adoption not recommended without clean data".
- 13 variants: a max-statistic adjusted interval (same bootstrap draws) is
  reported next to the plain 95% interval used by the gate.
- If several pass: lowest mean; ties within noise go to the simpler one.
- Holdout and fresh rows: calibrators and weights are fitted on the 8 dev folds'
  out-of-fold predictions only. If nothing passes, no variant is scored on them.
- The fresh set (matches after 2026-10-12) is a sanity check and decides nothing.

## Method notes

- Baseline reproduced: 0.982946 against 0.982919 in the registry. The registry
  rounds hyperparameters to 6 decimals, which probably explains the gap (not
  isolated). Paired differences use the reproduced baseline; the gate uses
  0.98292. Changing only the seed (4 seeds) gives 0.98289 to 0.98313.
- The committed `best_model.pkl` reproduces its holdout score: 0.988352.
- With near-zero prior sd, every calibrator returned the baseline exactly.
- `calibrated_xgb` in the October run (0.9864) trained its base on only 60% of
  the data. Here the base keeps all its data, so B and C are not a repeat.
- Betting odds were not used.

## Walk-forward results (14,359 identical rows)

Difference = variant minus baseline; negative is better.

| Variant | Mean log-loss | Difference | 95% interval | Adjusted for 13 variants | Folds better | 2018-2024 only | Gate |
|---|---|---|---|---|---|---|---|
| G baseline | 0.98295 | | | | | | |
| A1 PL-only XGBoost | 0.98527 | +0.00233 | +0.00128, +0.00337 | +0.00089, +0.00376 | 1 | +0.00182 | fail |
| A2 PL-only logistic | 0.98614 | +0.00319 | +0.00172, +0.00469 | +0.00114, +0.00525 | 1 | +0.00162 | fail |
| A3 PL weighted x3 | 0.98335 | +0.00040 | +0.00005, +0.00075 | -0.00009, +0.00089 | 2 | +0.00037 | fail |
| A4 blend G + A1 | 0.98357 | +0.00063 | +0.00010, +0.00114 | -0.00009, +0.00134 | 2 | +0.00047 | fail |
| B0 global temperature | 0.98319 | +0.00025 | -0.00020, +0.00069 | -0.00037, +0.00086 | 2 | +0.00028 | fail |
| B1 league temperature | 0.98322 | +0.00028 | -0.00018, +0.00074 | -0.00036, +0.00091 | 2 | +0.00031 | fail |
| B2 league vector scaling | 0.98324 | +0.00029 | -0.00046, +0.00107 | -0.00076, +0.00135 | 3 | +0.00034 | fail |
| C1 draw offset | 0.98290 | -0.00005 | -0.00053, +0.00043 | -0.00071, +0.00061 | 4 | -0.00005 | fail |
| C2 vector scaling | 0.98309 | +0.00014 | -0.00055, +0.00085 | -0.00083, +0.00112 | 3 | +0.00016 | fail |
| C3 league draw offset | 0.98286 | -0.00009 | -0.00059, +0.00041 | -0.00077, +0.00059 | 4 | -0.00010 | fail |
| C4 draw offset + closeness | 0.98299 | +0.00005 | -0.00044, +0.00053 | -0.00062, +0.00071 | 4 | +0.00005 | fail |
| **D1 50/50 with Poisson** | **0.98071** | **-0.00223** | -0.00312, -0.00135 | -0.00345, -0.00102 | 8 | -0.00152 | pass as written |
| D2 fitted weight (0.59-0.68) | 0.98072 | -0.00223 | -0.00327, -0.00119 | -0.00365, -0.00080 | 8 | -0.00151 | pass as written |

B and C cannot improve fold 2017 (identity there), so at most 7 folds can improve.
D1 also stays ahead on 2018-2024 (interval -0.00236, -0.00070).

Per-league difference, with 95% intervals for PL and D1:

| Variant | BL1 | FL1 | PD | PL | SA |
|---|---|---|---|---|---|
| A1 | 0 | 0 | 0 | +0.0110 (+0.0061, +0.0160) | 0 |
| A2 | 0 | 0 | 0 | +0.0153 (+0.0083, +0.0225) | 0 |
| A3 | 0 | 0 | 0 | +0.0019 (+0.0002, +0.0036) | 0 |
| A4 | 0 | 0 | 0 | +0.0030 (+0.0005, +0.0054) | 0 |
| B0 | -0.0000 | -0.0004 | +0.0002 | +0.0010 (+0.0001, +0.0021) | +0.0003 |
| B1 | +0.0000 | -0.0002 | +0.0003 | +0.0010 (+0.0002, +0.0019) | +0.0002 |
| B2 | +0.0007 | +0.0004 | -0.0004 | +0.0020 (+0.0008, +0.0033) | -0.0011 |
| C1 | +0.0002 | +0.0002 | -0.0009 | +0.0015 (+0.0004, +0.0026) | -0.0012 |
| C2 | +0.0005 | -0.0003 | -0.0001 | +0.0019 (+0.0003, +0.0035) | -0.0012 |
| C3 | +0.0003 | +0.0003 | -0.0008 | +0.0012 (+0.0004, +0.0020) | -0.0013 |
| C4 | +0.0004 | +0.0003 | -0.0008 | +0.0016 (+0.0005, +0.0027) | -0.0011 |
| D1 | -0.0009 (-0.0029, +0.0011) | -0.0035 (-0.0054, -0.0017) | -0.0013 (-0.0032, +0.0006) | -0.0024 (-0.0043, -0.0004) | -0.0030 (-0.0051, -0.0008) |
| D2 | -0.0006 | -0.0039 | -0.0011 | -0.0023 (-0.0045, +0.0000) | -0.0031 |

- **Premier League:** a specialist has too little data; the more PL-only it is,
  the worse it does.
- **Draws:** the model slightly underrates draws (mean 0.241 against 0.252
  actual), but not in the PL (0.234 against 0.229). Correcting for it helps PD
  and SA a little and hurts the PL.

## D1 on the old holdout (already seen, not a clean test)

2025-08-15 to 2026-10-12, 2,049 rows. D1 was selected over D2 on the lower mean
and simplicity.

| | Baseline | D1 | Difference (95% interval) |
|---|---|---|---|
| Overall | 0.98835 | 0.98921 | +0.00086 (-0.00071, +0.00244) |
| BL1 | 0.9623 | 0.9650 | +0.0027 |
| FL1 | 0.9944 | 0.9953 | +0.0009 |
| PD | 0.9685 | 0.9691 | +0.0006 |
| PL | 1.0356 | 1.0335 | -0.0021 |
| SA | 0.9776 | 0.9802 | +0.0026 |

The interval excludes the walk-forward gain of -0.00223 and also the 2018-2024
gain of -0.00152. Weighted by rows, this holdout and the fresh matches below
average about +0.0003 over 2,495 matches: no visible gain outside the folds on
which the Poisson constants were tuned.

## Fresh matches (sanity check only)

446 matches, 2026-10-16 to 2026-12-21, from current football-data.co.uk files.
The served model has never seen them.

| | Log-loss | Accuracy |
|---|---|---|
| Served model | 0.9806 | 0.5359 |
| D1 | 0.9783 | 0.5404 |
| Raw Poisson | 0.9776 | 0.5516 |
| Elo | 0.9840 | 0.5426 |
| Class prior | 1.0611 | 0.4507 |
| Uniform | 1.0986 | 0.4507 |

- Served minus Elo: -0.0034 (-0.0139, +0.0063). Served minus class prior:
  -0.0804 (-0.1217, -0.0342).
- D1 minus served: -0.0023 (-0.0055, +0.0011), so not resolved.
- Served model by league (72 to 100 matches each): BL1 0.9819, FL1 0.9917,
  PD 0.9441, PL 1.0200, SA 0.9663. Elo on the PL: 1.0186.
- The served model never picked a draw; 99 of the 446 matches were draws.

Rebuilt features match the old table on all 18,234 shared rows except 5 PD
matches on 11-12 October. The new files add one earlier match (Rayo Vallecano v
Athletic Club, 10 October) that the October table lacked.

## What would settle D1

Freeze D1 as it is (geometric 50/50, no fitted parameters) and score it beside
the served model on matches after 2026-12-21. The gap to detect is about 0.002.
On 446 matches the interval was about +/-0.003, so expect to need at least a full
season. Alternatively, re-tune the Poisson constants inside each fold and repeat.

Adoption would need (read from the code, not built or tested):

- A picklable blend class in `src/model/wrappers.py` holding the current XGBoost
  model. It receives a plain array, so it must find `pois_p_*` by position in
  `FEATURE_COLS`, and it should fall back to XGBoost alone if they are NaN.
- A new `best_model.pkl`, plus registry entries for its name and scores.
  `FEATURE_COLS` stays the same, so the feature-layout check in `model_store.py`
  still passes. `Dockerfile.serve` already copies all of `src`.
- A `train.py` candidate. Selection takes the lowest walk-forward mean, so adding
  D1 there would probably make the next retrain select it. That step is adoption.
- Tests, including pickle loading with the serving requirements.

`top_factors` needs no change: it perturbs inputs through `predict_proba`.
`evaluate.py` would use the slower KernelExplainer for an unknown class. No new
features or migration.

## Limits

- The baseline hyperparameters, Elo constants and Poisson constants were all
  tuned on these folds, so absolute walk-forward scores are optimistic for every
  variant. Group D benefits most.
- Intervals resample match-days. They do not cover retraining noise.
- Calibrator prior widths were fixed by judgement and not tuned.
