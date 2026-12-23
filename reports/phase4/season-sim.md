# Season simulation: how wide should the ranges be?

Tested on 2025-26. Simulate every game after a cutoff date from the ratings as they stood
that day, then compare with real wins through Feb 22 (before conference tournaments), for teams
with at least 5 games left. TAU is the standard deviation, in points, of a strength offset drawn
per team per run; it is taken out of single-game noise, so game win probabilities don't change.

Share of teams whose real win total fell in the 80% range (target 0.80), and CRPS (lower is
better):

| Cutoff | Div | TAU 0 | TAU 2 | **TAU 3** | TAU 4 | TAU 5 |
|---|---|---|---|---|---|---|
| Dec 22 | D1 | 0.69 / 1.227 | 0.74 / 1.218 | **0.79 / 1.210** | 0.85 / 1.218 | 0.90 / 1.243 |
| Dec 22 | D2 | 0.67 / 1.240 | 0.73 / 1.229 | **0.78 / 1.220** | 0.85 / 1.220 | 0.90 / 1.231 |
| Dec 22 | D3 | 0.67 / 1.196 | 0.73 / 1.179 | **0.80 / 1.171** | 0.85 / 1.171 | 0.92 / 1.187 |
| Jan 15 | D1 | 0.73 / 0.955 | 0.77 / 0.951 | **0.81 / 0.951** | 0.85 / 0.949 | 0.89 / 0.962 |
| Jan 15 | D2 | 0.73 / 0.925 | 0.76 / 0.916 | **0.79 / 0.914** | 0.83 / 0.915 | 0.90 / 0.922 |
| Jan 15 | D3 | 0.75 / 0.881 | 0.78 / 0.877 | **0.81 / 0.872** | 0.84 / 0.875 | 0.89 / 0.884 |

The average miss doesn't depend on TAU: about 1.7 wins from Dec 22 and 1.3 from Jan 15.

Conference title odds (log loss, TAU 0 -> 3): D1 1.705 -> 1.610 and 1.246 -> 1.218; D3 1.307 ->
1.243 and 1.144 -> 1.105; D2 slightly worse, 0.816 -> 0.871 and 0.506 -> 0.547 (one season of
favorites holding up). One value is used everywhere.

Limits: one season, and TAU was chosen on the same season it is reported on, though all three
divisions and both dates point to the same value.
