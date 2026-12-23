# Live Excitement

What the site shows during a game is a projection of its final Excitement, not the total so far:
Drama only accumulates, so a running total would look dull all night.

- **Reading the feed.** `readGame` (`site/lib/excite.mjs`) is a roster-free version of the pipeline's
  parser. Against the pipeline on 5,960 finished games (2025-26 and 2026-27), correlation is 0.996+ for win-probability
  swing, 0.99 for transition points, 1.00 for dunks, 0.91-1.00 for threes, 0.96-0.98 for pace and
  the lower team's efficiency.
- **Drama.** Swing so far + 10.3 x sqrt(share of game left) x normal density at the current win
  probability. The density term is a martingale under the win-probability model, so expected remaining
  swing has this shape; the constant was fit on 2025-26 and is steady from 10.1 to 10.8 until the last
  five minutes.
- **Style.** Style so far, per 40 minutes, with weight t / (t + 1500 s x share left); the rest is
  pregame expected Style, shrunk by 0.4.
- **Team quality and Stakes.** Pregame values, as in the final rating.

Projected against final Excitement, 685 rated 2026-27 games (games through December 6, not used to
fit the swing constant; the Style weight was chosen from three values on these games, which
differed by 0.2 points or less):

| Elapsed | Correlation | Mean abs. error | 90% within |
|---|---|---|---|
| Pregame (Watch Score formula) | 0.34 | 11.5 | |
| 5:00 | 0.54 | 9.0 | 18 |
| 10:00 | 0.66 | 7.8 | 16 |
| Halftime | 0.84 | 5.5 | 12 |
| 30:00 | 0.92 | 3.7 | 8 |
| 35:00 | 0.96 | 2.5 | 6 |
| 38:00 | 0.98 | 1.9 | 4 |
| Final | 1.00 | 0.6 | 1 |

Shown from five minutes in. The overnight pipeline run sets the official number.
