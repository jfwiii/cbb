# Tournament odds: backtest

Code: `pipeline/bids.py`, run inside the season simulation (2,000 runs per date here). Each cell is
teams that made the NCAA tournament / teams given the label. Labels go by the chance of getting in
without winning the conference tournament, so some bubble and lower teams get in by winning theirs.

## 2024-2026 seasons combined

The three model settings (one per division) were chosen on these seasons, so this is not a clean test.

| Division | As of | Lock | Near-Lock | Solidly In | On the Bubble | Outside Looking In | Must Win | Brier (base rate) |
|---|---|---|---|---|---|---|---|---|
| D1 | Dec 23 | 20/20 | 22/22 | 35/44 | 42/73 | 20/70 | 64/859 | 0.081 (0.152) |
| D1 | Jan 20 | 28/28 | 31/31 | 26/32 | 41/67 | 13/52 | 64/878 | 0.069 (0.152) |
| D1 | Feb 10 | 39/39 | 34/35 | 28/34 | 32/42 | 6/39 | 64/899 | 0.062 (0.152) |
| D2 | Dec 23 | 8/8 | 20/20 | 34/40 | 77/141 | 24/123 | 26/551 | 0.091 (0.168) |
| D2 | Jan 20 | 9/9 | 30/31 | 43/53 | 63/105 | 27/117 | 17/568 | 0.077 (0.168) |
| D2 | Feb 10 | 15/15 | 35/35 | 45/52 | 57/94 | 22/98 | 15/589 | 0.064 (0.168) |
| D3 | Dec 23 | 2/2 | 11/11 | 22/25 | 46/73 | 33/96 | 75/1022 | 0.077 (0.130) |
| D3 | Jan 20 | 8/8 | 19/19 | 23/28 | 39/59 | 29/78 | 71/1037 | 0.068 (0.130) |
| D3 | Feb 10 | 12/12 | 25/25 | 23/24 | 38/58 | 17/54 | 74/1056 | 0.064 (0.130) |

## 2023 season, not used to build the model

Ratings here come from game margins only, a simpler system than the site's, because the database
starts in 2024.

| Division | As of | Lock | Near-Lock | Solidly In | On the Bubble | Outside Looking In | Must Win | Brier (base rate) |
|---|---|---|---|---|---|---|---|---|
| D1 | Dec 23 | 1/1 | 8/8 | 9/11 | 25/41 | 7/22 | 20/277 | 0.091 (0.157) |
| D1 | Jan 20 | 5/5 | 9/10 | 12/12 | 22/31 | 2/20 | 20/282 | 0.071 (0.157) |
| D1 | Feb 10 | 8/8 | 13/13 | 11/11 | 15/23 | 3/13 | 20/292 | 0.061 (0.157) |
| D2 | Dec 23 | 0/0 | 7/7 | 15/17 | 23/44 | 8/43 | 7/175 | 0.088 (0.166) |
| D2 | Jan 20 | 2/2 | 17/17 | 11/15 | 17/32 | 6/36 | 7/184 | 0.069 (0.166) |
| D2 | Feb 10 | 8/8 | 13/13 | 11/14 | 18/34 | 6/28 | 4/189 | 0.059 (0.166) |
| D3 | Dec 23 | 0/0 | 0/0 | 9/10 | 18/32 | 6/31 | 31/337 | 0.103 (0.132) |
| D3 | Jan 20 | 1/1 | 4/4 | 13/15 | 11/21 | 6/26 | 29/343 | 0.088 (0.132) |
| D3 | Feb 10 | 1/1 | 13/14 | 6/7 | 10/19 | 6/15 | 28/354 | 0.084 (0.132) |

D1 and D2 hold up. D3 is weaker: early favorites were overrated and long shots underrated. Part of
that is the simpler ratings and part is the 2023 field list, which was read from bracket tags and
has a few teams too many (73 in D1 for 68 spots, 66 in D3 for 64). The site's own ratings did
better on D3 in 2024-2026.

## Limits

- These tests used a generic seeded bracket: D1 at neutral sites, D2 and D3 with a home edge for the
  better seed. All three divisions now use real formats (`conference-tournaments.md`).
- D1 is 76 teams from 2027 (44 at-large); the tests used the 68-team fields of the time.
- D3 2027 automatic bids are assumed to be one per conference with four or more eligible teams (43).
- Postseason bans are not included. Schools changing divisions are (`INELIGIBLE`).
- The odds stop on selection day: March 1 (D3), March 7 (D2) and March 14 (D1).
