# How much team quality discounts a close game

The Quality term of the Watch Score, Excitement and live Excitement is closeness (or Drama) times a discount for team quality Q (0-1).
Through December 2026 the discount was Q^1.5. From January 2027 it is 0.25 + 0.75 Q, in all three.

**Why.** Air Force 98, Utah 95 (OT, December 29) had Drama 99 and Q 38, kept 24% of its drama, and ranked about 51st of 149 D1 games
that week, behind 15 games decided by 15 or more.

**Test.** 5,164 rated 2026-27 games, all divisions, both ratings changed together. "Weak-team thriller": Drama 90+, Q at most 35.

| | Q^1.5 | 0.25 + 0.75 Q | 0.5 + 0.5 Q |
|---|---|---|---|
| Drama kept at Q 20 / 50 / 90 | 9 / 35 / 85% | 40 / 62 / 92% | 60 / 75 / 95% |
| Weak-team thriller beats a 20+ point blowout | 54% | 73% | 83% |
| ...a game with middling Drama (40-60) and Q 70+ | 27% | 43% | 56% |
| ...a thriller with Q 70+ | 6% | 11% | 18% |
| Share of the spread in Excitement from Drama / Q | 12 / 14% | 23 / 7% | 31 / 3% |
| Mean Watch Score / Excitement | 26.3 / 25.4 | 30.6 / 29.4 | 32.8 / 31.6 |
| Correlation, Watch Score with Excitement | 0.71 | 0.66 | 0.62 |

The correlation falls mostly because Q is the same number in both ratings, so leaning on it less removes agreement they shared by
construction; it isn't evidence about which discount is right. Nothing here picks a number: a quarter is a judgment (the
owner's, January 2027) between erasing thrillers between weaker teams and making team quality nearly irrelevant.

**Recalculation.** `watch.reweight` runs nightly and puts every stored Watch Score of the season on the current formula from its
stored components, which don't change. Excitement is computed fresh each night.
