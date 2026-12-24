# Tournament blend: does the site's rating add anything to Torvik's?

D1 games between D1 teams, 2024-25 through December 23, 2026, predicted from each system's ratings
as of the day before. Torvik's daily files were downloaded by hand and are not in this repo.
Weights and home edge were fitted on the other seasons. Error is RMSE of the final margin, in points.

| Games | n | Torvik | Site | 50/50 | Gain of 50/50 over Torvik (squared error, 95% interval) |
|---|---|---|---|---|---|
| Jan 15 to Selection Sunday | 5,546 | 11.119 | 11.120 | 11.097 | 0.49 (0.02 to 0.92) |
| Postseason, ratings frozen at Selection Sunday | 227 | 11.010 | 10.915 | 10.924 | 1.89 (-0.24 to 4.13) |

- From mid-January the two are equally accurate, and the best-fit weights are close to even (0.45 Torvik, 0.52 site).
- Early in the season Torvik is better: through December 14, 12.00 against 12.24.
- The gain is real but small, about 0.02 points of RMSE. The two correlate at 0.98 by then.

## Limits

- The site's settings were tuned on some of these same seasons, which may flatter it a little.
- The postseason sample is small, and it includes the NIT and other events. Its interval includes zero.
- KenPom and Massey were not tested. The site's rating may add less once they are in the blend.
