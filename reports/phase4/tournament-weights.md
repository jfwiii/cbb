# Tournament blend: what the weights should be

Data: Kaggle's March Machine Learning Mania 2026 files (not in this repo): weekly national ranks from
KenPom, Massey and Torvik, plus box scores, which let the site's own model run on past seasons.
Games: D1, mid-January to Selection Sunday (16,327 games, 2021-2026), and the NCAA tournament (334).
Slope, home edge and spread are always fitted on the other seasons. Brier is the contest's measure:
the squared gap between the win probability and the result. Lower is better.

## Making it fair

- The files have ranks, not ratings. Every rank, ours included, was converted with one shared curve.
- Published ranks run about two days behind their label (checked against Torvik's dated files), so the
  site's ratings were held back two days as well. Without that, ours looked better than it is.
- `TRK` is Torvik: it matches the 2025 and 2026 Torvik files at a 0.9995+ rank correlation.
- Massey's column seems to change in 2021. Before, it favors winning records, like Massey's "Rat"; after,
  it doesn't, like "Pwr". The blend uses Pwr, so 2021-2026 is the period that counts. This is
  inferred from the numbers, not documented.

## Results, 2021-2026

Weights are KenPom / Torvik / site / Massey.

| Blend | RMSE | Brier | Brier, NCAA tournament |
|---|---|---|---|
| KenPom alone | 11.164 | 0.1942 | 0.1966 |
| Site alone | 11.182 | 0.1945 | 0.1983 |
| Torvik alone | 11.195 | 0.1947 | 0.1968 |
| Massey alone | 11.287 | 0.1962 | 0.1969 |
| 50 / 25 / 0 / 25 (2026 page) | 11.148 | 0.1937 | 0.1959 |
| 50 / 12.5 / 12.5 / 25 | 11.150 | 0.1937 | 0.1961 |
| **35 / 25 / 25 / 15** | 11.145 | 0.1937 | 0.1963 |
| Equal | 11.147 | 0.1937 | 0.1962 |
| 30 / 30 / 30 / 10 | 11.146 | 0.1937 | 0.1965 |
| No Massey: 40 / 30 / 30 / 0 | 11.150 | 0.1938 | 0.1966 |

- Blending beats KenPom alone: the 2026 page's blend gains 0.36 in squared margin error (95% interval
  0.12 to 0.58) and was better in 5 of 6 seasons.
- Among sensible blends the weights are a tie. Refitting on resampled dates gives these 90% ranges:
  KenPom 25-50 (average 38), Torvik 20-40 (29), site 5-30 (17), Massey 10-25 (16).
- With the site's ratings at full detail instead of ranks, 35/25/25/15 beats the 2026 blend by 0.32
  (0.19 to 0.45), in all 6 seasons. That flatters the site, since the others are still ranks.
- 2015-2026 gives the site more weight (about 55) and Massey about 10, but includes the older Massey.
- The NCAA tournament alone (334 games) can't separate any of these.

## Limits

- Ranks lose detail that March's real ratings will have, most of all for the best teams.
- The site's settings were tuned on 2024-2026, which may flatter it a little.
