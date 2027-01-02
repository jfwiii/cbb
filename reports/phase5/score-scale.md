# Tournament Stakes, and a scale where 50 is a typical game

January 2, 2027. Stakes were settled first, because tournament games set the top of the scale.

**Replay.** 2025-26 scored as of each game's own morning (`watch.backfill`), 4,882 games: every fourth day until conference
tournaments were near (each counted four times), then every day. It uses 2027 conference tournament formats, and hides later
tournament rounds, whose matchups would give away who won.

## Stakes in tournament games

**NCAA tournament: 100 for every game.** The loser's season is over, so this is what Stakes already measures. Tested and dropped:
- *National title chances at stake.* Near 0 for most first-round games (median 1 point for the two teams together in D1), and
  highest for Duke-Siena (22): it rewards a favorite playing anyone.
- *80 to 100 by round.* Worth 6 points of Watch Score at most, and games on the same day are mostly in the same round.

**Conference tournaments: winning it counts**, as well as the bid, whichever moves more. They are usually the same thing, so they
aren't added together. Without it, a final between two teams sure of a bid had almost nothing at stake.

| Stakes | Before | After |
|---|---|---|
| Houston-Arizona, Big 12 final | 3 | 100 |
| Purdue-Michigan, Big Ten final | 0 (5 without the first bug below) | 100 |
| Virginia-Duke, ACC final | 30 | 100 |
| Finals, median (D1, D2, D3) | 100, 0, 100 | 100, 100, 100 |
| Semifinals, median (D1, D2, D3) | 100, 100, 100 | 100, 100, 100 |
| Earlier rounds, median (D1, D2, D3) | 19, 48, 30 | 19, 59, 30 |

94 of 95 finals score 100. The other, Centenary-Gwynedd Mercy, scores 69; the 2027 format doesn't match that 2026 bracket.

**Two bugs found on the way.** Bid odds close on selection day, which zeroed the bid and seed Stakes of finals played that day (five
of 30 in D1 in 2026, including the SEC and Big Ten, and 12 of 23 in D2); Stakes now run through it, while published odds still close. And conference rivals
meeting in the NIT (Wichita St.-Tulsa, March 24, 2026) were tagged as a conference tournament game; tagging now ends on selection day.

## The scale

The combined score was a plain weighted sum. A typical game got about 35, mostly because Stakes are near 0 in half of all games and
Quality needs both closeness and good teams. It now goes through a fixed curve (`SCALE` in `pipeline/watch.py`) that puts the
season's median at 50 with a bell-shaped spread of 15, easing to 100 at the top:

| Combined | 13 | 19 | 26 | 36 | 49 | 63 | 78 | 100 |
|---|---|---|---|---|---|---|---|---|
| Shown | 19 | 31 | 40 | 50 | 60 | 69 | 81 | 100 |

| Shown score | 10th pct | Median | 90th | 99th |
|---|---|---|---|---|
| Watch Score, 2025-26 replay | 31 | 50 | 69 | 84 |
| Excitement, 2025-26 replay | 23 | 50 | 68 | 84 |
| Watch Score, 2026-27 through January 1 | 27 | 46 | 63 | 77 |
| Excitement, 2026-27 through January 1 | 19 | 45 | 63 | 78 |
| Watch Score, conference tournaments | 42 | 63 | 77 | 89 |
| Watch Score, NCAA tournament | 63 | 73 | 87 | 96 |

- One curve for both scores, so they still compare directly. The order of games doesn't change.
- Fixed, not reset by day or month. November and December of 2025 had medians of 47-48, like this season so far.
- The spread of 15 is narrower than the owner's baseball site uses: at that width the best game of most busy days would be in the
  90s, with no room left for March.
