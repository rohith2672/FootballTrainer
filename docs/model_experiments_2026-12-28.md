# Model experiments, 2026-12-28 (TICKET-034)

Status: pre-declaration, written before any variant was scored. Only the
baseline had been reproduced at this point.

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
