# Do chances move as far as Stakes says?

2026-12-31. Stakes is a team's chance of something with a win, less its chance with a loss. If that is right, the
published chances should move by about that much once the game is played.

**Test.** Nine game days (2026-01-10 to 02-14 and 2026-12-19; D1, D2 and D3; 2,393 team-games). Simulate the season
as it stood that morning, then the next morning with that day's results and new ratings, and compare each team's
actual move with the move predicted for the result it got. A slope of 1 means they moved as far as predicted.
Only predicted swings of 2 points or more.

| | Slope before | Correlation | Slope after the fix | Correlation |
| --- | --- | --- | --- | --- |
| NCAA bid | 0.56 | 0.91 | 0.94 (0.91-0.96) | 0.95 |
| Conference title | 0.22 | 0.43 | 1.01 (0.96-1.06) | 0.91 |

**What was wrong.** Every simulated season gives each team a hidden strength offset (3 points). Seasons where a team
wins tonight are also seasons where it is better than we think, and the bid and seed swings credited all of that to
the game. Titles came from a separate simulation without offsets, whose chances didn't match the published ones, which
also makes the title's "before" slope look worse than its size error (large title swings ran about 1.5 times too big).

**The fix.** All three now come from the season simulation, with each run weighted by the inverse of the team's chance of
the result it got in that run (`bids.swing`), so winners and losers are equally good teams. Conference tournament
games are not weighted: their chances are set inside the bracket simulation.

**Scale.** Swings are smaller, so a full score went from 50 points to 35: 2-4% of D1 and D2 games and 9-12% of D3 games
in a conference week.
