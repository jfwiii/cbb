# Should the ratings limit blowouts or favor recent games?

Question: the site does neither, while KenPom, Torvik and Massey each handle at least one of them
differently. Is that right for the games tournament ratings are used for?

Method: D1 games from January 15 to the end of the season, 2024 through 2026 (8,714 games; 346 after
Selection Sunday). Ratings are refitted each day from earlier games, changing one thing at a time.
Each version's predicted margins are rescaled using the other seasons, so a method that shrinks
margins isn't punished for scale alone. Gain is the drop in squared margin error against the current
settings (positive is better), with a 95% interval from resampling dates. 2024 has no preseason prior.

| Version | RMSE | Gain (95% interval) | Log loss | RMSE after Selection Sunday |
|---|---|---|---|---|
| **Current** (400-day half-life, full margins) | 11.155 | | 0.5697 | 11.128 |
| Recency: 30-day half-life | 11.242 | -1.94 (-3.05 to -1.01) | 0.5722 | 11.929 |
| Recency: 60-day | 11.166 | -0.26 (-0.75 to 0.18) | 0.5693 | 11.395 |
| Recency: 90-day | 11.154 | 0.01 (-0.28 to 0.28) | 0.5690 | 11.255 |
| Recency: 150-day | 11.151 | 0.07 (-0.07 to 0.20) | 0.5692 | 11.174 |
| Margin capped at 15 | 11.244 | -2.01 (-2.82 to -1.21) | 0.5731 | 11.479 |
| Margin capped at 20 | 11.202 | -1.06 (-1.69 to -0.47) | 0.5712 | 11.379 |
| Margin capped at 30 | 11.162 | -0.15 (-0.48 to 0.16) | 0.5696 | 11.184 |
| Diminishing returns, strong (log, 10) | 11.204 | -1.11 (-1.70 to -0.53) | 0.5713 | 11.303 |
| Diminishing returns, mild (log, 40) | 11.160 | -0.12 (-0.37 to 0.14) | 0.5696 | 11.178 |
| Surprising margins count less (past 12 points off) | 11.156 | -0.04 (-0.39 to 0.29) | 0.5690 | 11.165 |
| Expected blowouts count up to 75% less | 11.165 | -0.24 (-0.54 to 0.08) | 0.5703 | 11.213 |

- Strong versions of either idea are clearly worse. Mild versions are a tie. None is clearly better.
- Recency looked slightly better in 2026 (90-day: +0.45) and worse in 2024 (-0.44). Watch it.
- Two of the three seasons were also used to choose the current settings, and the blowout versions are
  simple stand-ins for the other systems' rules, not copies of them.
