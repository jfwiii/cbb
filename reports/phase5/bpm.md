# BPM-style player rating (Phase 5)

**Why not fit to on/off.** NBA BPM is a regression of box-score stats on multi-year adjusted
plus-minus. One college season of on/off data is nearly pure noise: a player's on-floor margin
relative to his team in odd games correlates 0.08 with the same in even games (8,354 players,
150+ possessions each half). Player-level coefficients fitted to it don't generalize (cross-season
R² ≈ 0).

**Method.** Per-event values come from **team seasons**, where the signal is strong: team adjusted
offense and defense (vs. the division average) regressed on team box-score rates per 100
possessions, 2023-24 and 2024-25, all divisions.

| Offense (R² 0.82) | Value | Defense (R² 0.57) | Value |
| --- | --- | --- | --- |
| Made 2 | +0.86 | Defensive rebound | +1.50 × 25% |
| Made 3 | +1.73 | Steal | +1.65 |
| Made FT | +0.70 | Block | +0.61 |
| Missed FG | −0.82 | Personal foul | +0.14 |
| Missed FT | −0.55 | | |
| Offensive rebound | +0.88 × 60% | | |
| Assist | +0.17 | | |
| Turnover | −0.95 | | |

The defensive fit controls for opponents' misses and non-steal turnovers, which aren't credited to
anyone. A player's raw rating applies these values to his per-100 rates on the floor relative to
the average for his position (guards vs. forwards/centers) in his division. Rebounds are largely
shared with teammates, so individuals get a share of the team value (25% defensive, 60%
offensive; chosen by the test below). Finally each team's ratings get a constant so the
minutes-weighted sum equals the team's adjusted margin (offense and defense separately), which
carries defense the box score can't see and opponent strength. BPM = OBPM + DBPM, in points per
100 possessions over an average player.

**Test: next-season impact** (design requirement: against ORtg + Usg). For each team, returning
players' prior-season metric weighted by their next-season minutes, added to last season's team
rating and returning-minutes share; fitted on 2023-24 → 2024-25, R² on 2024-25 → 2025-26 (758
teams):

| Predictors of next-season team rating | Test R² |
| --- | --- |
| Last season's team rating | 0.676 |
| + returning minutes | 0.678 |
| + returners' ORtg + Usg value | 0.458 |
| + returners' BPM | **0.699** |

| Rebound credit (defensive × / offensive ×) | Tuning R² |
| --- | --- |
| 1.00 / 1.0 | 0.655 |
| 0.60 / 0.6 | 0.659 |
| 0.25 / 0.6 | **0.661** |
| 0.15 / 0.6 | 0.661 |

BPM adds real information about next season; the ORtg + Usg value (offense only, volatile for
low-minute players) makes predictions worse. Full credit for rebounds put rebounding big men at
the top of every list; a quarter of the team value for defensive rebounds fixes that and predicts
best.

**Next step it enables:** a BPM-weighted returning-talent term in the preseason prior (the
returning-minutes weight alone didn't help in Phase 3).
