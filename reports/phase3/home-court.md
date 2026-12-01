# Home court in close games (Phase 3 follow-up)

**Symptom** (Phase 3 backtest): home teams given a 30-50% chance won 3-5 points more often than
predicted.

**Diagnosis** (2024-25 and 2025-26 predictions, current settings, each from earlier games only):

| Home win prob (non-neutral) | Games | Actual − predicted margin |
| --- | --- | --- |
| under 30% | 4,522 | +0.89 |
| 30-50% | 5,496 | +0.74 |
| 50-70% | 7,058 | +0.10 |
| over 70% | 11,046 | +0.05 |

Road underdogs don't overperform, so the ratings aren't simply too spread out. Split by game type,
the clean pattern is in **conference games**, both seasons: home underdogs beat the prediction by
about a point and home favorites fall short by 0.3-0.8, with the crossover near the home edge, not
at zero. Conference games finish closer than the neutral-court rating gap implies (familiar
opponents). D1 and D2 show it; D3 barely. Non-conference games are noisier with no clean trend.

**Fixes tested** (prediction-time only; ratings unchanged). Tuned on 2024-25, scored on 2025-26
with daily refits:

| Setting | 2025-26 MAE | Log loss | Brier | Home 30-50% bin: predicted / actual |
| --- | --- | --- | --- | --- |
| Current | 9.288 | 0.5210 | 0.1758 | 0.407 / 0.454 |
| Conference gap × 0.94 | **9.273** | 0.5213 | 0.1758 | 0.407 / 0.444 |

A separate home-underdog bonus (up to +0.5 to +1.5 points as the home team gets weaker) helped in
a quick check but added nothing once ratings refit daily, so it stays at zero.

**Adopted:** `conf_scale = 0.94` (conference games: the neutral-court gap is multiplied by 0.94).
The home-underdog calibration gap shrinks from 4.7 to 3.7 points; what remains is real but no
simple term removed it without costing elsewhere.
