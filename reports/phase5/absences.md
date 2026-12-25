# Missing and returning players

D1, D2 and D3 games of 2023-24 to 2025-26, from each team's ninth game on, with ratings as of the day
before. For each player averaging 10+ minutes: the team's margin against the prediction in games he
missed (`pipeline/absences.py` uses the result).

| Minutes per game | Absences | Margin vs. prediction |
|---|---|---|
| 10-15 | 19,467 | +0.5 |
| 15-20 | 11,395 | +0.1 |
| 20-25 | 8,881 | -0.3 |
| 25-30 | 8,013 | -0.7 |
| 30+ | 4,230 | -1.3 |

By games already missed (20+ minutes): none -0.8, one -0.4, two or three -1.1, four to six -0.8, seven
to eleven -0.5, twelve or more +0.1. Standard errors are 0.1-0.2.

- **Cutoffs:** 20+ minutes a game, three or more games played, up to 11 straight missed.
- **Returns are shown for context, not because they tested well.** Teams getting a 20-minute player back
  did not beat the prediction in his first game (after one missed game -0.5, two or three +0.4, four to
  six -1.9, seven to eleven +0.3, the last two on 556 and 213 cases).
- A 20-minute player who missed the last game plays the next one 56% of the time; after three missed, 27%;
  after ten, 6%.
- **As a prediction input:** a value gap built from box-score value, minutes and who actually played has a slope
  of about 0.5 in every division. In D1 it takes the miss from 8.92 to 8.90 points overall and from 9.03 to 8.84
  in the 5% of games with a gap of 3+ points. Using the last game's lineup instead gives no real gain, so
  predictions are not adjusted. Worth revisiting for NCAA tournament games if official availability reports return.
- Absences of several teammates overlap, so the rows are not independent.

## Should predictions guess who will sit?

No. A player's chance of playing the next game, by straight games missed (20+ minutes a game, all
divisions, 2024-2026): none missed 97%, 1 missed 56%, 2 missed 37%, 3 missed 27%, 4-6 missed 16%,
7-11 missed 7%, 12+ missed 2%. Weighting each player's value by those chances, over 21,376 games:

| Lineup information | Average miss (points) |
|---|---|
| None | 9.053 |
| Chance of sitting, from games missed | 9.045 |
| Same lineup as last game | 9.045 |
| Who really played | 9.035 |

The guess gains 0.008 points a game overall and made D3 slightly worse (9.455 to 9.464). The chances
were measured on the same games, which flatters it a little. The rating already contains the games a
player missed, and box scores can't see a planned return. So only sourced news adjusts a prediction,
at half the player's estimated value (`pipeline/availability.py`).
