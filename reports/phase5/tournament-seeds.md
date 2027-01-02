# Seeds and regions on tournament games

`pipeline/seeds.py` labels every conference and NCAA tournament game and gives each team its seed.

| Games | Seeds | Region and round |
|---|---|---|
| D1 conference | ncaa.com's scoreboard | none |
| D2, D3 conference | worked out (below), or typed into `data/tournament/conf-seeds-<season>.csv` | none |
| D1 NCAA | ncaa.com's bracket | both; opening-round games take the region they feed |
| D2 NCAA | ncaa.com's bracket | both; ncaa.com leaves D2 regions unnamed, so a region is the one its teams share |
| D3 NCAA | the field isn't seeded | round only; ncaa.com leaves the bracket's four parts unnamed |

**ncaa.com's D1 seeds.** 896 conference tournament games, 2024-2026: every one has both seeds. There are three typos: UC San
Diego (2026) and Missouri State (2026) were listed with two seeds, and two 2025 Big Sky teams shared one. Those go by the
method below, or stay blank.

**Working out D2 and D3.** Our conference standings nearly give the order, but ties are broken by rules we don't have, and our record can
be a game off the conference's. `infer` tries every order close to the standings, keeps those that would produce exactly the games on the
schedule, and names a seed only if all the good ones agree.

Graded on D1, 2024-2026, where the seeds are known: 394 of 396 match after the tournament. The two misses are ncaa.com's typo (UC
San Diego and Cal Poly, 2026), where `infer` is right: San Diego is listed 5th the next day. The three tolerances were picked on these games, from four settings.

| Teams given a seed | Before the first games | After the tournament |
|---|---|---|
| D2, 2025 and 2026 | 160 of 272 | 193 of 404 |
| D3, 2025 and 2026 | 180 of 350 | 238 of 465 |

This used the 2027 formats on earlier seasons, and a conference that changed its field or bracket can't fit, so 2027 should do better. It
also depends on the `start` dates in the format files: a wrong one puts tournament games in the standings.

**End to end**, on March 2026: all 67 D1 and 63 D2 NCAA games have both seeds and a region through the regional finals; 298 of 301 D1
conference tournament games have both seeds.
