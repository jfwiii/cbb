# Bracket optimizer

2026-12-30. `site/lib/pool.mjs`, run in the browser by `pool.worker.mjs`; tab on `/tournament/` (D1 only).

**What it does.** Plays the tournament thousands of times from the page's own ratings, fills in thousands of
brackets the way the public does, and searches for the bracket that finishes first most often in a pool of the
given size. The chance to win shown comes from separate tournaments the search never saw. Ties split the win.
Overrides (a team must, or can't, reach a round) hold throughout the search.

**Public picks are an estimate.** A pick is a logit on rating gap and seed gap, with an extra lean to the
favorite, and brackets differ in how closely they follow the favorites (`PUBLIC`). It was fitted to the rates
ncaa.com published for its 2026 Bracket Challenge:

- [Duke the top pick to win](https://www.ncaa.com/news/basketball-men/article/2026-03-19/duke-again-nations-top-pick-win-2026-ncaa-tournament)
- [Correct Sweet 16 picks per bracket](https://www.ncaa.com/live-updates/basketball-men/d1/were-tracking-all-games-perfect-brackets-2026-ncaa-tournament)
- [The most-picked champion each year](https://www.ncaa.com/news/basketball-men/quest-perfect-bracket/2026-04-07/most-picked-march-madness-champion-every-year-2014) (about 27% on average over ten tournaments)

| Check | Real | Model |
| --- | --- | --- |
| Duke to the Final Four, 2026 | 61% | 58% |
| Sweet 16 teams right per bracket, 2026 mean | 9.52 | 9.64 |

Without differences between brackets, the simulated public was too uniform: the mismatch with the real Sweet 16
distribution was 15.9 points, against 6.6 with them. One season was fitted, so check it again on 2027.

**Results on the 2026 field** (standard scoring, before the first game, by our ratings):

| Pool | Optimized | All favorites | Average entry |
| --- | --- | --- | --- |
| 25 | 11.3% | 6.3% | 4% |
| 100 | 3.4% | 0.8% | 1% |
| 1,000 | 0.95% | 0.01% | 0.1% |

With five people the favorites are nearly the best plan. Runs with different random seeds move the chance to win
by about a point in small pools. All of it assumes our ratings are right about every team, and the 2026 model
settings were known when these were run, so it says how brackets compare, not how much they would really win.
