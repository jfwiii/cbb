# Backtest: tune 2024–25, test 2025–26

Generated 2026-11-30T08:18:34+00:00. Every prediction uses only games before its date. Tuning sweeps refit every 3 game dates; the numbers below refit daily. The test season never influenced any setting.

## Settings

| Setting | Default | Tuned |
| --- | --- | --- |
| lam | 3.0 | 3.0 |
| lam_tempo | 3.0 | 3.0 |
| half_life_days | 75.0 | 400.0 |
| blowout_cap | 18.0 | 60.0 |
| blowout_scale | 12.0 | 12.0 |
| prior_keep | 0.6 | 0.75 |
| sigma_inflate | 1.1 | 1.1 |
| sigma_floor | 9.0 | 9.0 |
| scale | additive | additive |
| hca_mode | fit | fixed |
| hca_value | 2.0 | 1.5 |
| hca_lam | 1000000.0 | 3000.0 |
| ret_weight | 0.0 | 0.0 |

Win-probability spread (sigma) multiplier from the tuning season: 1.0.

Home edge at the end of the tuning season (tuned settings): D1 +2.9 pts/game (2.14/100 per side); D2 +2.4 pts/game (1.67/100 per side); D3 +2.2 pts/game (1.53/100 per side)

**Test season 2025–26, all divisions**

| | Games | MAE | RMSE | Log loss | Brier | Accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| Tuned model | 14,724 | 9.31 | 11.85 | 0.5221 | 0.1762 | 72.4% |
| Default settings | 14,724 | 9.41 | 12.03 | 0.5296 | 0.1787 | 72.5% |
| Baseline: last season's final ratings | 14,724 | 10.57 | 13.41 | 0.6001 | 0.2068 | 67.3% |
| Baseline: home court only | 14,724 | 12.03 | 15.40 | 0.6712 | 0.2392 | 59.6% |

**Test season 2025–26, D1**

| | Games | MAE | RMSE | Log loss | Brier | Accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| Tuned model | 5,613 | 9.19 | 11.63 | 0.5331 | 0.1819 | 70.9% |
| Default settings | 5,613 | 9.29 | 11.83 | 0.5438 | 0.1849 | 71.0% |
| Baseline: last season's final ratings | 5,613 | 10.40 | 13.20 | 0.6098 | 0.2118 | 66.3% |
| Baseline: home court only | 5,613 | 11.55 | 14.88 | 0.6588 | 0.2331 | 61.5% |

**Test season 2025–26, D2**

| | Games | MAE | RMSE | Log loss | Brier | Accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| Tuned model | 4,070 | 9.21 | 11.81 | 0.5365 | 0.1815 | 71.8% |
| Default settings | 4,070 | 9.28 | 11.93 | 0.5407 | 0.1831 | 71.4% |
| Baseline: last season's final ratings | 4,070 | 10.61 | 13.45 | 0.6232 | 0.2165 | 65.1% |
| Baseline: home court only | 4,070 | 11.64 | 14.90 | 0.6744 | 0.2407 | 59.8% |

**Test season 2025–26, D3**

| | Games | MAE | RMSE | Log loss | Brier | Accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| Tuned model | 5,041 | 9.52 | 12.12 | 0.4981 | 0.1657 | 74.7% |
| Default settings | 5,041 | 9.65 | 12.33 | 0.5049 | 0.1682 | 74.9% |
| Baseline: last season's final ratings | 5,041 | 10.74 | 13.61 | 0.5706 | 0.1934 | 70.2% |
| Baseline: home court only | 5,041 | 12.87 | 16.34 | 0.6825 | 0.2447 | 57.3% |

## D1 vs. the tournament composite (Selection Sunday 2026)

Composite = 50% KenPom, 25% Torvik, 25% Massey, for the 68-team field (`data/reference/tournament-2026-composite.csv`). Our AdjEM as of the same date.

| | Teams | Spearman (rank) | Pearson (value) |
| --- | --- | --- | --- |
| Tuned settings | 68 | 0.987 | 0.992 |
| Default settings | 68 | 0.986 | 0.987 |

## Calibration (test season, all divisions, tuned model)

| Predicted bin | Games | Predicted | Actual |
| --- | --- | --- | --- |
| 0-10% | 506 | 5.4% | 4.9% |
| 10-20% | 782 | 15.2% | 15.0% |
| 20-30% | 1,098 | 25.2% | 26.1% |
| 30-40% | 1,271 | 35.3% | 38.6% |
| 40-50% | 1,585 | 45.2% | 50.3% |
| 50-60% | 1,770 | 55.0% | 55.0% |
| 60-70% | 1,905 | 65.0% | 64.8% |
| 70-80% | 1,951 | 74.9% | 74.5% |
| 80-90% | 1,915 | 84.9% | 84.5% |
| 90-100% | 1,941 | 95.4% | 95.8% |

## Tuning path

- start: MAE 9.435
- round 1: lam=2.0: MAE 9.417
- round 1: half_life_days=120.0: MAE 9.398
- round 1: half_life_days=400.0: MAE 9.389
- round 1: blowout_cap=10.0: MAE 9.387
- round 1: blowout_cap=60.0: MAE 9.386
- round 1: prior_keep=0.75: MAE 9.380
- round 1: hca_mode=prev: MAE 9.375
- round 1: hca_lam=300.0: MAE 9.374
- round 1: hca_lam=3000.0: MAE 9.372
- round 2: lam=3.0: MAE 9.340
- round 2: hca_mode=fixed: MAE 9.338
- round 2: hca_value=1.5: MAE 9.336
