# Conference tournament simulation: D3 check

Code: `pipeline/conf_tourney.py`. Tested on the 2024-2026 seasons with 2027's formats and dates
shifted to each year (4,000 runs per date). 117 champions are known from the NCAA fields.

| As of | Champion's average title odds | Brier (lower is better) |
|---|---|---|
| February 10 | 37% | 0.0678 |
| First round (Tuesday) | 40% | 0.0648 |
| Semifinals (Friday) | 55% | 0.0499 |
| After the finals | 98% | 0.0028 |

- On February 10 the real formats and the old generic bracket score the same (0.0678 each). The real
  ones earn their keep once tournaments start, which the generic bracket couldn't follow at all.
- After the finals, all 40 known 2026 champions are at 100%. The misses in 2024 and 2025 come from formats
  and calendars that differ from 2027's, and from games missing in the source.
- ncaa.com had the wrong winner in at least three of these games (for example St. Norbert 65,
  Aurora 59 in 2026, though Aurora played in the final), and one was 0-0. The simulation goes by which team plays on.

## Limits

- PAC and Skyline seed by division and SCAC gives division winners byes; all are seeded by overall
  conference record here. Real pairings take over once the first round is listed.
- Ties are broken at random until then, not by each conference's tiebreakers.
- A provisional member can win the tournament but not the bid; it goes to the runner-up here.
