# Data issues: fast games, double listings and a weekly recheck

January 2, 2027. The Status page listed 57 open issues. Pulling the 31 rows with more than a pace flag again from ncaa.com fixed none
of them, but it showed that some of the "issues" were ours.

## Fast games

Games above 95 possessions per 40 minutes were kept out of the ratings. They are real: the points match the final, both teams'
possessions agree as well as in other games, and the same pressing teams play them (Greenville, Grinnell, Belhaven). The fastest in
four seasons is 125. The limit is now 130 (`PACE` in `pipeline/ingest.py`); points still have to match the final.

Backtest, daily refits, on the same games before and after (average margin miss):

| Season | All games: old limit | Player stats must add up too | Points match (used) | Games of affected teams: old | Used |
|---|---|---|---|---|---|
| 2024-25 | 9.328 | 9.327 | **9.325** | 9.123 | **9.097** |
| 2025-26 | 9.273 | 9.273 | **9.269** | 9.761 | **9.723** |
| 2026-27 so far | 9.866 | 9.865 | **9.863** | 10.767 | **10.689** |

A small gain overall, as it should be for about 70 games a season, and better in every season. Requiring complete player stats
helped less, and no other game has to meet that. In 2026-27 through December 29, 16 teams move by more than half a point, mostly
Greenville (-3.8 to -10.7), Concordia (TX) (8.0 to 13.7) and Grinnell (7.2 to 2.7). Predictions already made stay as they were.

## Games listed twice

ncaa.com sometimes has one game under two ids. Both finals counted in records (South Alabama-Fresno St., November 27) and neither
in the ratings, and two unplayed pairs counted twice in projections. `drop_copies` keeps the better copy. Finals with different
scores are left flagged.

## Weekly recheck

The nightly job asks for the last three days again. `recheck` now also asks, once every seven days, for this season's games with an
open issue or no final score. It stores an answer only if something got better, and an error can no longer wipe a stored box score.
Rechecked play-by-play goes in its own archive file (`pbp-<date>r<MMDD>.jsonl.gz`), so the day's file isn't overwritten.

First run, on a copy of the database: it found 16 finished games whose results never arrived. With all three changes, open issues
fall from 57 to 15, and 6 of 6,910 finals this season stay out of the ratings.
