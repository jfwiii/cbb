# Conference tournament simulation: D1, D2 and D3 checks

Code: `pipeline/conf_tourney.py`. Tested on the 2024-2026 seasons with 2027's formats and dates
shifted to each year (4,000 runs per date). 117 champions are known from the NCAA fields.

| As of | Champion's average title odds | Brier (lower is better) |
|---|---|---|
| February 10 | 37% | 0.0678 |
| First round (Tuesday) | 39% | 0.0654 |
| Semifinals (Friday) | 54% | 0.0513 |
| After the finals | 98% | 0.0028 |

- On February 10 the real formats and the old generic bracket score the same (0.0678 each). The real
  ones earn their keep once tournaments start, which the generic bracket couldn't follow at all.
- After the finals, all 40 known 2026 champions are at 100%. The misses in 2024 and 2025 come from formats
  and calendars that differ from 2027's, and from games missing in the source.
- ncaa.com had the wrong winner in at least three of these games (for example St. Norbert 65,
  Aurora 59 in 2026, though Aurora played in the final), and one was 0-0. The simulation goes by which team plays on.

## D2

Same test for D2 on 2024-2026: 68 champions known, 2027 formats and dates shifted to each year.

| As of | Champion's average title odds | Brier (lower is better) |
|---|---|---|
| February 18, real formats | 32% | 0.0525 |
| February 18, generic bracket | 32% | 0.0530 |
| Monday of tournament week | 38% | 0.0485 |
| Thursday | 48% | 0.0407 |
| Friday | 56% | 0.0341 |
| After the finals | 97% | 0.0024 |

Before the tournaments the two are again even, and no 2027 team's NCAA odds moved more than 2.2 points.
The conference sites couldn't be opened from the build environment; formats come from search results, school
schedule releases and the 2025 and 2026 results in our own data.

## D1

Same test for D1 on 2024-2026: 93 champions known, 2027 formats and dates shifted to each year.

| As of | Champion's average title odds | Brier (lower is better) |
|---|---|---|
| February 24, real formats | 31% | 0.0568 |
| February 24, generic bracket | 28% | 0.0582 |
| Monday of the last week | 51% | 0.0411 |
| Thursday | 63% | 0.0313 |
| Friday | 69% | 0.0275 |
| After the finals | 95% | 0.0039 |

- The real formats help a little before the tournaments, on NCAA odds too (0.0543 against 0.0555).
- For 2027 the largest changes from the generic bracket are teams playing the tournament at home: McNeese's
  NCAA odds go from 40% to 54%, Penn's from 27% to 37%, South Florida's from 13% to 18%.
- Misses after the finals are conferences whose 2024-2026 calendar or membership differs from 2027's.
- St. John's gets no home edge at Madison Square Garden, though it plays some home games there.

Correction, December 25: the midweek rows first published for D3 and D2 were slightly too good. The test
kept games listed up to three days ahead, which gave away who would reach the later rounds. All three
tables now use only pairings known on the day. The site was never affected.

## Limits

- PAC, Skyline, CIAA and PSAC seed by division and SCAC gives division winners byes; all are seeded by overall
  conference record here. Real pairings take over once the first round is listed.
- Ties are broken at random until then, not by each conference's tiebreakers.
- A provisional member can win the tournament but not the bid; it goes to the runner-up here.
- The Great Northwest and PacWest play at a member's gym; until the 2027 hosts are known, nobody gets a home edge.
