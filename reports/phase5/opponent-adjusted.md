# Opponent-adjusted player stats: does it work? (2026-12-31)

Offline test, `pipeline/opp_adjust.py`. See "What shipped" at the end for the version on the site.

**Question.** Does adjusting a player's first-half stats (through December 31) for the opponents he faced
predict his unadjusted stats from January on better than the unadjusted first half does? That was the
rule set in DESIGN.md before the test. 2023-24 to 2025-26, all divisions, in-division games, players with
100+ minutes in each half (about 19,300 player-seasons).

**Method.** Each team-game rate is modeled as league + team + opponent + venue, with opponents shrunk by how
much they really differ. A player's total is divided by the attempts he'd need at a league-average
defense: each game's attempts count for more against soft opponents and less against tough ones. Both versions are pulled toward the
position average by whatever amount predicts best, so neither gets a head start.

| Stat | Typical shift (pts) | Share of later differences explained, % | Gain (90% range) | D1 | D2 | D3 | Slope | Helps? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ORtg | 2.2 | 16.7 → 17.6 | +0.87 (+0.64 to +1.07) | +0.98 | +0.00 | +1.07 | 1.16 ± 0.10 | Yes |
| FT rate | 1.2 | 31.2 → 31.6 | +0.42 (+0.28 to +0.57) | +0.81 | +0.02 | +0.09 | 1.17 ± 0.13 | Yes |
| Pts/100 | 0.4 | 58.2 → 58.6 | +0.41 (+0.34 to +0.48) | +0.76 | +0.09 | +0.13 | 1.27 ± 0.08 | Yes |
| BLK% | 0.1 | 56.1 → 56.4 | +0.33 (+0.17 to +0.48) | +0.57 | +0.12 | +0.07 | 1.10 ± 0.17 | Yes |
| ORB% | 0.2 | 52.9 → 53.2 | +0.28 (+0.18 to +0.38) | +0.47 | -0.07 | +0.25 | 1.28 ± 0.16 | Yes |
| TS% | 0.8 | 10.3 → 10.6 | +0.26 (+0.15 to +0.37) | +0.36 | -0.08 | +0.18 | 1.25 ± 0.19 | Yes |
| STL% | 0.1 | 30.3 → 30.5 | +0.19 (+0.09 to +0.30) | +0.21 | -0.01 | +0.25 | 1.10 ± 0.20 | Yes |
| DRB% | 0.3 | 49.9 → 50.1 | +0.18 (+0.08 to +0.28) | +0.13 | +0.13 | +0.31 | 0.78 ± 0.09 | Yes |
| AST% | 0.5 | 63.6 → 63.7 | +0.17 (+0.07 to +0.27) | +0.29 | +0.26 | -0.14 | 0.74 ± 0.09 | Yes |
| eFG% | 0.8 | 8.9 → 9.0 | +0.13 (+0.04 to +0.23) | +0.22 | -0.10 | +0.17 | 1.04 ± 0.23 | Yes |
| 3PA rate | 1.4 | 83.5 → 83.6 | +0.05 (-0.02 to +0.14) | -0.01 | +0.11 | +0.08 | 0.55 ± 0.05 | No clear gain; about half the adjustment shows up later |
| 2P% | 1.1 | 14.0 → 14.0 | +0.05 (-0.07 to +0.18) | +0.22 | -0.25 | +0.03 | 0.61 ± 0.17 | No clear gain |
| FT% | 0.4 | 23.9 → 23.9 | +0.01 (-0.02 to +0.04) | +0.01 | +0.00 | +0.02 | 0.70 ± 0.43 | No (control) |
| Mid% | 1.3 | 1.0 → 1.0 | -0.00 (-0.04 to +0.04) | -0.06 | -0.03 | +0.08 | 0.48 ± 0.99 | No |
| 3P% | 0.5 | 1.7 → 1.7 | -0.02 (-0.05 to +0.01) | -0.03 | -0.02 | -0.00 | -0.64 ± 0.90 | No |
| TOV% | 0.7 | 30.3 → 30.2 | -0.10 (-0.27 to +0.09) | +0.33 | -0.62 | -0.15 | 0.41 ± 0.10 | D1 only |
| Rim% | 1.4 | 5.6 → 5.5 | -0.12 (-0.22 to -0.03) | -0.09 | -0.14 | -0.12 | -0.21 ± 0.36 | No, worse |

Slope: how much of the adjustment shows up later (1 = exactly right, 0 = none). Gains are in percentage
points of the variance explained. ORtg and Pts/100 use "Pts/100" opponent effects.

**What it says**
- **ORtg gains the most**, in D1 and D3. Using our own opponent AdjD in place of the fitted effect is a little better: +0.97 overall
  (D1 +0.90, D2 +0.03, D3 +1.65), slope 0.97. (Not what shipped: see the end.)
- **Shooting percentages split.** TS% and eFG% improve; the pieces don't. 3P%, mid-range and rim
  percentages have small samples and little opponent signal, and adjusting rim% made predictions worse.
  Free throws, the control, do nothing, as they should.
- **D2 gains little or nothing anywhere.** Its schedules are more alike (shifts about 60% of D1's).
- **Rebound, assist, steal and block rates** improve reliably, but they typically move by 0.1 to 0.5 points: too little to
  notice in a table.
- **Turnover rate** helps in D1 and hurts in D2, so it fails the rule overall.
- The gains are real but modest: most of what makes a half-season stat unreliable is sample size, not schedule.

**Size, ORtg.** Over a full season the shift has a standard deviation of 2.3 to 3.0 points in D1, 1.3 to 1.7 in
D2, 2.3 to 2.5 in D3; one D1 player in ten moves 4 to 5 points or more. Of the top 25 (40%+ of minutes, 20%+ usage), 15 to
19 stay in the D1 top 25. Through December 30, 2026, the D1 leader changes from Darren Harris (Indiana, 148.1 → 145.3) to
Aden Holloway (Alabama, 143.3 → 151.2).

**BPM doesn't need it.** It's already anchored to the team's schedule-adjusted margin. The leftover, a player whose
games were tougher or easier than his team's, is worth about 0.6 points of ORtg (2 at the 99th percentile).

**Limits.** Out-of-division games are left out of both versions. Seventeen stats were tested, so one borderline result could be luck;
the "Yes" rows are all well clear of zero. Per-division gains have no ranges shown and are noisier.

## What shipped: "Adjust for opponents" on the Players pages

PPG, ORtg, TS%, eFG% and FTr, in all three divisions, off by default. D2 is included so the switch is the same everywhere (owner's call);
it neither clearly helps nor hurts there.

The test above left games outside the division out of both versions, but the site's stats include them. Measured against what
the site shows (gain in points of variance explained, 90% range; 2023-24 to 2025-26):

| Stat | Drop outside games | Rate each outside level | Outside games at face value (shipped) | D1 | D2 | D3 |
| --- | --- | --- | --- | --- | --- | --- |
| ORtg | worse than unadjusted | +0.39 | **+0.62** (+0.41 to +0.80) | +0.77 | -0.04 | +0.96 |
| FT rate | worse | +0.38 | **+0.36** (+0.24 to +0.46) | +0.80 | -0.04 | +0.04 |
| Points | worse | +0.30 | **+0.28** (+0.21 to +0.34) | +0.56 | +0.06 | +0.07 |
| TS% | worse | +0.05 | **+0.16** (+0.06 to +0.26) | +0.28 | -0.07 | +0.16 |
| eFG% | worse | -0.05 | **+0.10** (-0.01 to +0.19) | +0.14 | -0.08 | +0.16 |

The version was picked after seeing these three, so the gains are slightly flattering. eFG% is borderline. ORtg uses the fitted
points effect; the site's AdjD was only tested with outside games rated (+0.54). The shown value is the unadjusted
stat divided by how easy the player's schedule made it, so nothing else about it changes.

Among players with 40% of minutes (through December 30, 2026), the ORtg shift has a standard deviation of 2.5 in D1, 1.6 in D2 and 2.1 in D3; PPG about 0.2.
The D1 ORtg examples above (Harris, Holloway) come from the first version, and differ on the site.
