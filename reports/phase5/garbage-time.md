# Garbage time: backtest (Phase 5)

Question: does ignoring the decided stretch of games ("garbage time") improve the ratings?

Method: for every game whose play-by-play final score matches the box score (35,459 games,
2024-25 and 2025-26), a rule marks the first second-half moment the game is decided. From there
the game is dropped from the fit: points are the score at that moment and possessions are scaled
by the share of game time played. Ratings are otherwise the tuned production settings
(reports/phase3). Each prediction uses only earlier games and is scored against the **full**
final margin. Tuning season 2024-25 (with a 2023-24 prior), test season 2025-26; refits every
3 game dates.

| Rule | Games trimmed (25-26) | MAE 2024-25 | MAE 2025-26 | Log loss 2025-26 | MAE March 2026 |
| --- | --- | --- | --- | --- | --- |
| No trimming | 0% | **9.336** | **9.301** | **0.5218** | **8.846** |
| Lead 15, last 4 min | 41.1% | 9.387 | 9.390 | 0.5236 | 8.997 |
| Lead 18, last 5 min | 32.3% | 9.413 | 9.395 | 0.5235 | 9.021 |
| Lead 20, last 8 min | 28.9% | 9.441 | 9.461 | 0.5255 | 9.084 |
| Lead 25, last 12 min | 18.3% | 9.469 | 9.492 | 0.5266 | 9.140 |
| Lead 30, 2nd half | 10.8% | 9.493 | 9.523 | 0.5288 | 9.146 |
| Sliding: 12 + 1.0 per minute left | 46.0% | 9.605 | 9.720 | 0.5323 | 9.379 |
| Sliding: 10 + 1.5 per minute left | 51.9% | 9.544 | 9.629 | 0.5294 | 9.253 |
| Sliding: 15 + 1.0 per minute left | 35.0% | 9.560 | 9.631 | 0.5297 | 9.266 |

**Result: no rule helps; every one makes predictions worse in both seasons and in March, and
the more of a game a rule removes, the worse it does.** This matches the Phase 3 finding that
down-weighting blowouts hurt: across D1-D3, how far a team pulls away carries real information
about its strength. Ratings keep counting full games. The parser still records when each game
was decided (`pbp_game.garbage_sec`, rule 15 + 1.0 per minute left) for reference.
