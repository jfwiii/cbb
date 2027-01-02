# College Basketball Stats Hub — Design Doc

Nov 26, 2026

## Overview

**jfwiii.net College Basketball** (cbb.jfwiii.net) covers three ways to follow men's college basketball: March Madness, favorite teams across D1 and D2, and "what's worth having on tonight." It holds every D1 and D2 game, plus D3 if the Phase 0 data check passes. It updates itself every morning after the night's games and turns into a tournament landing page in March.

**Goals**

- KenPom-style ratings for each division, with conference filters and conference pages.
- Cleaning The Glass–style team pages: four factors on offense and defense with percentile ranks, and side-by-side matchup comparisons.
- A nightly Watch Score that ranks the upcoming games across divisions.
- A tournament mode that reuses the tournament.jfwiii.net model (composite rating, Monte Carlo, Path Analysis, TV Guide), extended to the D2 tournament.

**Not in v1:** women's basketball (the schema leaves room for it), live in-game updates, lineup and on/off stats, betting lines, NAIA and JUCO.

## Next steps

As of 2026-12-31. Update this list as items finish.

**For the owner**
- Send any notes on the tournament pages. They go in the main navigation on January 1, 2027.
- Optional: delete the old tournament site's earlier Netlify deploys. Keep the current one, which runs the redirect.

**On the next full game days**
- "Switch to this now" fires: seen on Air Force at Utah, Dec 29. It would have come on with 8:00 left (tied), then gone quiet from 5:55 to 0:45 while Air Force came back from 10 down. A "lead shrinking fast" trigger was considered and passed on (owner, Dec 29). Still to judge on more games: whether it comes early enough, given a feed a minute or two behind.
- Live scores lost whole divisions after 8 PM ET; fixed Dec 29 and checked with three and six scoreboards. If it recurs, `why` in `/api/live` gives the error.
- Live Excitement works on D2 and D3 games (checked Dec 30): shown on every live game with a Watch Score, and on 29 of 30 finals within a point of the published rating. It now shows nothing when a play-by-play feed skips more than 12 points, seen in 3 of 135 games.

**The D1 tournament blend: KenPom 35, Torvik 25, the site 25, Massey 15** (decided 2026-12-24)
- Fitted on 2021-2026 (`reports/phase4/tournament-weights.md`): any sensible blend beats KenPom alone, and sensible blends tie with each other.
- Judge tournament predictions by Brier score, as Kaggle's March Machine Learning Mania does: on past tournaments first, then late-season games. A blend has to beat KenPom alone.
- The ratings come by hand: no KenPom subscription or API. `pipeline/composite.py` reads the saved tables, matches team names and writes the blend to `data/composite/`; the saved tables stay in `/private/` (not in git). All three readers are proven on real files (2026-12-24): every one of the 365 D1 teams matched. KenPom and Massey are saved from the browser as a single-file page (.mhtml).
- Save KenPom's and Massey's tables between the bracket's release and the first game: their pages show only current ratings. Torvik's daily file can be downloaded later. D2 needs Massey's D2 table after the D2 bracket.
- Massey goes in by power rating. The 2026 page used only its rank, converted to points, which squeezed the gaps between top teams.

**Before conference tournaments start (February 16 in D3, late February in D1 and D2): tournament mode**
1. All three divisions have real conference tournament formats (`data/reference/conference-tournaments-2027-*.csv`), title odds on team and conference pages, and tournament odds that run to selection day (`SELECTION`: D3 March 1, D2 March 7, D1 March 14).
2. In early February, recheck the rows marked `open` or `2026`, the `start` dates (games from then on count as tournament games, so a wrong date puts them in the standings) and C2C's automatic bid (`NO_AUTO`; assumed to have none). D2: the hosts of the Great Northwest and PacWest (not found, treated as neutral), the GAC's site, and the eight formats carried over from 2026. D1: the SoCon's first 11-team bracket, the America East's dates, the MAC's opening-round sites, the UAC's final date, the byes in the Pac-12, WCC and ASUN (third-party reports), and the rows marked `2026`.
3. D1 and D2 NCAA tournament pages are built (2026-12-25) and go in the navigation on January 1. Bid and top-seed chances feed Stakes (Dec 30). Matchup pages and the bracket optimizer are done. Still to do: the news scan for injuries in March (see Tournament mode).
4. In early March, confirm when the big bracket contests lock for the 76-team field. If they lock at the opening round (March 16) instead, change `lockTime` in `site/lib/calendar.mjs`.
5. Seeds and regions show on tournament games: Scoreboard, game pages and team schedules (`pipeline/seeds.py`, built Jan 2, 2027; `reports/phase5/tournament-seeds.md`). During D2 and D3 conference tournaments, fill the blanks from each conference's published bracket in `data/tournament/conf-seeds-2027.csv` (conf_id,slug,seed). On February 16, check the first games.
6. NCAA tournament games score 100 for Stakes, and winning a conference tournament counts (built January 2, 2027; `reports/phase5/score-scale.md`). Check the first conference tournament games on February 16, a selection-day final on March 1, 7 or 14, and the first NCAA games.

**Methodology page audit** (January 2, 2027; owner's rule): the page stays in sync with the code. `python -m tools.methodology` compares its numbers with the code and lists entries to reread when their code changes. It runs in the tests and on every push (`.github/workflows/tests.yml`). Steps are in `CLAUDE.md`.

## Decisions locked

These were settled on 2026-11-26. Code should treat them as requirements, not suggestions.

| Area | Decision | Reason |
| --- | --- | --- |
| Name | jfwiii.net College Basketball, at cbb.jfwiii.net | Owner's call |
| Timeline | A working site as soon as possible. No date targets; the only fixed deadline is tournament mode before conference tournaments start. | Owner's call |
| Play-by-play | Store raw PBP for every game from launch. Parse it in Phase 5, showing derived stats only where a per-game quality flag passes. | Hard to backfill later. Parsing messy D2/D3 feeds shouldn't hold up launch. |
| Rating scale | A separate adjusted-efficiency fit for each division. Games against other divisions count toward records only. | Too few crossover games to put the divisions on one scale reliably. |
| Stat depth at launch | Team four factors, adjusted ratings and predictions, plus player box-score advanced stats. Phase 5 adds on/off and a BPM-style rating. | All of the launch set comes from box scores, the reliable layer. |
| Stack | Next.js static export on Netlify, redeployed only when code changes. Each night's data (JSON and CSV) is published to GitHub Pages from a public repo and loaded in the browser from a configurable base URL. The pipeline runs on GitHub Actions; the SQLite file and raw PBP are GitHub Release assets. | Public repos get unlimited Actions minutes. The site needs only Netlify's free tier. |
| Watch Score | 35% close game between good teams, 35% style (80% expected pace and scoring, 20% style contrast), 30% stakes. No team is pinned or boosted. | It should reflect style preferences, not rooting interests. |
| FT rate | FTM / FGA (Dean Oliver) | Owner's call |
| Downloads | Every team and player table downloads as CSV, plus nightly bulk CSV files | Owner's request; costs nothing because it's built from data already published |
| Look and feel | Dark theme, uppercase headings, pills and glyph markers, matching tournament.jfwiii.net | One family of sites |

## Architecture

```
Nightly pipeline (GitHub Actions, public repo, ~4:15 a.m. ET + ~10:15 a.m. ET catch-up)

  ncaa.com JSON ─────────┐
  ESPN API (D1 backup) ──┼──> Ingest + validate ──> SQLite database
  Presto/Sidearm (gaps) ─┘    (upsert by source       (games, boxes, ratings_daily;
                               game id; box totals     GitHub Release asset)
                               = final score;                 │
                               team crosswalk)                │ full recompute
                                    │                         v
                                    v                 Ratings + simulations
                              Raw PBP archive         (ridge fit per division,
                              (daily Release-asset     predictions, Watch Score,
                               bundles; parsed in      season + bracket sims)
                               Phase 5)                       │
                                                              v
  cbb.jfwiii.net  <── fetches JSON in browser ──  Site JSON + CSV export
  (Next.js static export on Netlify;                (gh-pages branch,
   redeploys only on code changes)                   served by GitHub Pages)
```

One scheduled job runs every step in order. Raw PBP is archived on the side, so Phase 5 can parse it without scraping again. The site never reads the database directly, only the JSON exported from it.

## Data sources

ncaa.com's JSON feeds are the main source for all three divisions. ESPN backs up D1, and school or conference stat pages fill D2/D3 gaps. stats.ncaa.org is not scraped nightly because the NCAA blocks scrapers there ([dwillis](https://buttondown.com/dwillis/archive/rails-against-the-machine/)).

| Source | Coverage | Role | Risk |
| --- | --- | --- | --- |
| ncaa.com scoreboard and game JSON, via the [henrygd/ncaa-api](https://github.com/henrygd/ncaa-api) route pattern (self-host its Docker image or call ncaa.com directly) | Scoreboards for D1/D2/D3, plus each game's box score, play-by-play and team stats | Main source for schedule, results, box scores and raw PBP | Unofficial, so the format can change. D2/D3 box and PBP completeness is unverified. The public demo is limited to 3 requests/second. |
| ESPN site API (scoreboard with `groups=50` for all of D1, plus game summary) | All of D1; lower divisions are thin | D1 cross-check and fallback; broadcast network for the Tonight page | Unofficial. Without `groups=50` it returns only Top 25 games. |
| PrestoSports / Sidearm school and conference stat pages (StatCrew-style box score and PBP) | Most D2/D3 programs, d3hoops.com | Gap filler, one parser per host format | Many hosts and slightly different markup |
| stats.ncaa.org | Everything, official | Manual reference and spot checks only | Blocks automated scraping |
| KenPom, Torvik, Massey | D1 (Massey also covers D2/D3) | Tournament-mode composite inputs only, as on tournament.jfwiii.net | No subscription needed: only the free ratings table on kenpom.com's front page is used, and only in March. Torvik and Massey are free too. Automated pulls are out (see Open questions). |

**Phase 0 coverage check (do this before building anything else)**

1. Pull every D1, D2 and D3 game from the most recent complete week of this season, Nov 16–22, 2026, through the ncaa.com game endpoints. That tests today's feed formats, and early-season weeks are full of crossover and non-NCAA opponents, which stress the team crosswalk.
2. Also pull one week of 2025–26 conference play (Jan 12–18, 2026). Backfill and tuning depend on past seasons, so confirm those games are still served in full.
3. For each division and week, report the share of games with: a final score, a box score for both teams, any PBP, and PBP that includes substitution events.
4. Check that box-score team totals add up to the final score, and how often team names match the crosswalk automatically.
5. Run the same pull from a GitHub Actions runner to confirm cloud IPs aren't blocked (FanGraphs blocked them for the mlb app). If they are, fall back to a self-hosted runner.
6. Decide: D3 ships if box-score coverage is at least 95%. Any division below that gets a PrestoSports/Sidearm fallback parser, written conference by conference.

## Database schema

The database is one SQLite file, with team-season and game as the central grains. A season is roughly 16,000 games: about 32,000 team box rows, 400,000 player box rows, and (from Phase 5) 6–7 million PBP events. Raw PBP JSON is stored gzipped outside the database, so the core file stays small.

| Table | One row per | Key fields |
| --- | --- | --- |
| `seasons` | season | season\_id (2027 = 2026–27), start/end dates, tournament dates |
| `conferences` | conference × season | conf\_id, season\_id, division, name, short\_name |
| `teams` | program | team\_id, canonical name, slug, colors, logo |
| `team_seasons` | team × season | team\_id, season\_id, division, conf\_id, returning\_min\_pct (feeds the preseason prior) |
| `team_aliases` | source name | source, source\_key, team\_id (the crosswalk; unknown names fail loudly) |
| `games` | game | game\_id, season\_id, date, tipoff\_utc, home/away team\_id, neutral, game\_type (regular / conf\_tourney / ncaa / nit / other), is\_conference, crossover (true when the teams are in different divisions), status, scores, num\_ot, broadcast, source + source\_game\_id, updated\_at |
| `team_game_box` | team × game | game\_id, team\_id, opp\_id, FGM/FGA, 3PM/3PA, FTM/FTA, OREB, DREB, AST, STL, BLK, TOV, PF, PTS, minutes, poss |
| `players` / `player_seasons` | player / player × team-season | name, jersey, class, position, height |
| `player_game_box` | player × game | same counting stats as the team box, plus starter and minutes |
| `pbp_raw_index` | game | game\_id, source, object-storage path, fetched\_at, byte size, checksum |
| `pbp_events` (Phase 5) | event | game\_id, seq, period, clock\_sec, team\_id, player\_id, event\_type, shot\_type (rim / 2pt jumper / 3), made, points, running score, raw\_text |
| `game_quality` | game | has\_box, has\_pbp, box\_totals\_match, pbp\_has\_subs, pbp\_reconciles\_to\_box, pbp\_quality\_ok |
| `ratings_daily` | team × date | AdjO, AdjD, AdjEM, AdjT, ranks, SOS, non-conference SOS, luck, model\_version |
| `team_factors_daily` | team × date × split | raw and schedule-adjusted four factors for offense and defense; split = season / last10 / conference |
| `predictions` | game × model\_version | projected score, possessions, home win probability, created\_at (frozen before tip, used for backtests) |
| `watch_scores` | game | score 0–100, component values (JSON), style tags |
| `sim_runs` / `sim_team_results` | simulation / team × run | kind (conference / ncaa\_d1 / ncaa\_d2), stage, round-by-round probabilities |
| `ingest_runs` | nightly run | started\_at, source, games expected vs. fetched, errors, duration |

The full schedule is loaded at the start of the season and refreshed weekly. That way Tonight, predictions and simulations always have future games to work with.

## Stats and ratings methodology

Each division gets its own opponent- and venue-adjusted efficiency fit, recomputed every night, following KenPom and Torvik. Three additions come from general statistics: shrinkage tuned on held-out games, validation that only ever predicts forward in time, and an uncertainty band shown with every rating.

**Possessions** (average of the two teams' estimates). 0.475 is the usual college free-throw coefficient; the NBA convention is 0.44.

```latex
\text{Poss} = \text{FGA} - \text{OREB} + \text{TOV} + 0.475 \cdot \text{FTA}
```

**Four factors**, for offense and (as opponent values) defense:

- eFG% = (FGM + 0.5 × 3PM) / FGA
- TOV% = TOV / Poss
- ORB% = OREB / (OREB + opponent DREB). On defense this is the opponent's ORB%.
- FTr = FTM / FGA (Dean Oliver)

Oliver's 40/25/20/15 weights are only approximate. Instead, each division-season gets its own weights from a regression of efficiency on the four factors, and those weights drive the factor-contribution chart on team pages.

**Adjusted efficiency**

```latex
\text{PPP}_{\text{off}} = \mu + O_{\text{team}} - D_{\text{opp}} + h \cdot \text{venue}
```

- **Model:** ridge regression on one row per team-game. This is the same as a random-effects model that shrinks every team toward average until the data pulls it away. KenPom adjusts multiplicatively instead (each game's raw efficiency × the national average ÷ the opponent's adjusted defense) ([KenPom](https://kenpom.com/blog/ratings-explanation/)). The backtest compares this additive fit with the same fit on log efficiency (the multiplicative version) and keeps whichever predicts better.
- **Recency:** a mild exponential decay with its half-life tuned in the backtest. KenPom has cut back on recency weighting over time ([KenPom](https://kenpom.com/blog/ratings-methodology-update/)), so start gentle.
- **Blowouts:** lopsided games are down-weighted by how far the margin ran past the projected margin. KenPom added variable game weights to handle runaway margins ([KenPom](https://kenpom.com/blog/?p=267)). Torvik discounts a blowout of a much weaker opponent by as much as 75% ([DBR forum summary of T-Rank](https://forums.dukebasketballreport.com/forums/showthread.php?p=1124670)).
- **Garbage time (Phase 5, needs PBP):** stop counting possessions once a game is decided. KenPom found that once a lead reaches about 18 points with five minutes left, the rest of the game tells you nothing about the next meeting ([KenPom](https://kenpom.com/blog/?p=1921)). Torvik freezes efficiency once the game is no longer in question ([T-Rank FAQ](https://adamcwisports.blogspot.com/p/every-possession-counts.html)).
- **Venue:** one home-court value per division, in points per 100 possessions. Neutral sites get 0; D2 regional hosts in March get home.
- **Preseason prior:** last season's final AdjO and AdjD, scaled by the share of minutes returning (from player box scores), then pulled toward the conference mean. Its weight fades as games pile up. The fade rate is tuned in the backtest, not fixed at a game count. KenPom keeps some preseason influence early on for the same small-sample reason ([KenPom](https://kenpom.com/blog/?p=473)).
- **Tempo:** the same structure on possessions per 40 minutes gives AdjT.
- **Uncertainty:** every rating carries a standard error from the fit. Ranks show an 80% range on hover, and teams with few in-division games are flagged. Before fitting, check that each division's schedule links every team to every other (early-season D3 can split into islands).

**Schedule-adjusted factors:** the same model run on each factor.

**SOS** = average opponent AdjEM, also given for non-conference games only. **Luck** = actual wins minus the sum of pregame win probabilities.

**Predictions:** projected possessions from both teams' AdjT, combined multiplicatively. Margin = AdjEM difference × possessions / 100, plus h for a home game. Win probability = Φ(margin / σ), with σ fit per division. Predictions are frozen before tip with a model\_version.

**Validation**

1. Time-ordered only: for each date, fit on games before it and predict that day's games. Never random cross-validation, which would let the future leak in.
2. Tune every setting (ridge penalty, recency half-life, blowout weight, prior fade, home court, σ) on 2024–25, and report accuracy on 2025–26, which tuning never sees. The test season must be separate from the tuning season, or the reported accuracy flatters the model. Testing on the most recent season shows how it handles today's game. Once the numbers are reported, re-tune on both seasons together for the production model, and track live accuracy through 2026–27.
3. Metrics: margin MAE and RMSE; log loss and Brier score for win probabilities; a calibration plot (predicted vs. actual win rate in 10% bins).
4. Baselines to beat: home court alone, and last season's final ratings carried forward. For D1, also check rank correlation with the tournament page's 2026 composite (50% KenPom, 25% Torvik, 25% Massey) for the 68-team field, using our ratings as of Selection Sunday (`data/reference/tournament-2026-composite.csv`).

**Small samples:** the uncertainty band and rank range carry the small-sample warning; values are not greyed out. Player leaderboards default to at least 40% of team minutes, plus shooting minimums when sorting by a shooting percentage (per team game: 1.5 3PA, FTA or rim attempts; 1 mid-range attempt; 3 FGA for eFG% and TS%). Both are on by default and can be switched off; values below a shooting minimum are greyed. An NCAA option uses the official qualifiers (also Sports Reference's): per game played, 2.5 3PM for 3P%, 2.5 FTM for FT%, 5 FGM for eFG%, 10 PTS for TS%, and 75% of team games; Rim% and Mid% have no official standard and keep the site minimums.

**Conference ratings:** each conference is ranked by its members' average AdjEM. Projected standings and title odds come from the season simulation.

**Tournament odds** (`pipeline/bids.py`, shown on the team page's season projection): each simulated season plays the conference tournaments (`pipeline/conf_tourney.py`: real formats where collected, otherwise generic) and fills the field. D1 is 76 teams from 2027 (32 automatic, 44 at-large); D2 and D3 are 64, D2 by region. At-large bids go by wins above bubble plus logistic noise. Labels go by at-large chance: Lock 99%+, Near-Lock 90%, Solidly In 70%, On the Bubble 30%, Outside Looking In 10%, Must Win Conference Tournament below that; the overall chance is shown beside the label. Backtest: `reports/phase4/tournament-odds.md`. Yearly upkeep: `INELIGIBLE` and `FIELD`. With real formats (all three divisions in 2027) the odds use actual results and run to selection day (`SELECTION`); a season without them stops when conference tournaments start (`UNTIL`).

**Season simulation** (`pipeline/season_sim.py`): 10,000 runs of every remaining scheduled game, by division, every night. It gives each team a projected regular-season record with an 80% range and the chance of each win total, its projected conference record, title odds (ties share) and top-4 odds. Each run draws a strength offset for every team (standard deviation 3 points) that carries through all its games, while each game keeps its pregame win probability; without it the ranges were too narrow in the 2025-26 check (`reports/phase4/season-sim.md`). Games against another division use the historical win rate for that pairing and venue. Conference tournament games are tagged `conf_tourney` and left out of regular-season records and title odds; in Stakes they count for the tournament title, bids and top seeds.

## Watch Score

Every upcoming game gets a 0–100 Watch Score built from the owner's viewing preferences: a close game between good teams, an unusual style, and stakes. No team is pinned or boosted; favorite teams' games rank on the same terms as everyone else's.

```latex
W = 100 \cdot \left( 0.35 \, C \, (0.25 + 0.75 \, Q) + 0.35 \, X + 0.30 \, S \right)
```

Each component runs from 0 to 1. The weights and the 0.25 floor are constants in `pipeline/watch.py`.

| Component | Weight | What it measures | How it's computed |
| --- | --- | --- | --- |
| C × (0.25 + 0.75Q) — Quality (close and good) | 35% | A likely close game between two good teams | C = 1 − 2·\|p − 0.5\|, where p is the predicted win probability. Q = the geometric mean of the two teams' AdjEM percentiles within the division. A quarter of C counts whoever is playing and the rest scales with Q (owner's choice, January 2027, replacing Q^1.5, which all but erased close games between weaker teams: `reports/phase5/quality-discount.md`). |
| X — Style | 35% | Expected style (80%) and style contrast (20%) | Expected style: each team's average realized Excitement Style in its games so far (last season's average, regressed 40%, counts as 4 games), plus predicted possessions and total points, fitted to realized Style and mapped to 0–1. Style contrast: each team's z-scores within its division for AdjT, adjusted eFG% (offense and defense), TOV% forced, ORB%, 3PA rate and AdjD; the largest \|z\| in the game, scaled from 0 at 1σ to 1 at 3σ, plus 0.15 (capped at 1) for a strength-vs-strength pairing or a tempo tug-of-war. December 2026 tuning pass: the old extremes-only X predicted realized Style at r 0.06 and leaned toward blowouts; the new X, r 0.50 (fit on 2025-26, tested on 2026-27). Mismatch tags still show but add nothing. |
| S — Stakes | 30% | How much the result changes what a team is playing for | The gap between a team's chances if it wins and if it loses, for three things: a share of the conference regular-season title, an NCAA bid, and a top seed (No. 4 or better in D1, No. 1 in the region in D2, top 16 in D3). Each takes the larger of the two teams' gaps, they add up, and 35 points scores 100. All come from the nightly season simulation, counting only what the result itself does (`reports/phase5/stakes.md`). In a conference tournament, winning it counts too, in place of the bid if it moves more. NCAA tournament games score 100: the loser is out. |

**Scale.** The combined score goes through a fixed curve (`SCALE` in `pipeline/watch.py`) so that 50 is a typical game of a full season; Excitement uses the same one, and the site gets it in `excitement/live.json`. Set from a replay of 2025-26 (`reports/phase5/score-scale.md`). Don't refit it during a season.

**Style tags** appear as pills, in three kinds, and each names the factor involved. Only strength-vs-strength tags and Tempo Tug-of-War add to the Watch Score (the style-contrast bonus); the other mismatches are shown as descriptions only, since they predicted blowouts (Drama in the low 30s for Open Season and Second-Chance Feast).

- **Shared extremes** (both teams): Track Meet (both top 10% in tempo), Rock Fight (both bottom 10%), Shooting Gallery (both top 10% in eFG%), Glass War (both top 10% in ORB%), Turnover Chaos (both top 10% in TOV% forced).
- **Strength vs. strength** (one team's top-10% offense in a factor against the other's top-10% defense in it): Unstoppable vs. Immovable, e.g. "Unstoppable vs. Immovable: on the glass."
- **Mismatches** (top 10% against bottom 10% in the same factor): Tempo Tug-of-War (fastest vs. slowest), Open Season (elite shooting vs. a bottom-10% eFG% defense), Second-Chance Feast (elite offensive rebounding vs. poor defensive rebounding), Pickpocket Alert (a turnover-prone offense vs. a ball-hawking defense), Parade to the Line (an elite FTr offense vs. a foul-prone defense).

**Display.** Each game shows its score, three small component bars, its tags, the TV or stream source, and tip time in ET. A division filter (All / D1 / D2 / D3) and a minimum-score slider sit above the list.

**Why a number is what it is.** Hovering over or tapping Quality, Style or Stakes on the Scoreboard and game pages opens a note (`site/components/Why.js`, sentences in `site/lib/why.mjs`). Stakes notes give a team's chances with a win and with a loss, saved as `why` in the Watch Score's components.

**Names on the site.** Live and postgame Excitement use the Watch Score's three terms: Quality (`Drama * (0.25 + 0.75 * Q)`), Style and Stakes. "Drama" and "team quality" are names for the code, data files and this document only.

**Excitement.** After the final, `scaled(100 * (0.35 * Drama * (0.25 + 0.75 * Q) + 0.35 * Style + 0.30 * S))`: the Watch Score formula with realized Drama (win-probability movement) for C and realized Style for X. Q and S are the pregame values stored with the Watch Score, which is frozen once a game's day arrives. Games without a Watch Score (between divisions) get Drama and Style only. Because Q and S are shared, the Best Games panel reports the correlation with Excitement and, separately, of the predictions alone: the average of C and X against the average of Drama and Style.

**Feedback loop (Phase 5).** The Excitement rating goes into an archive, like watchingbaseball.com's. It makes it possible to check whether the pregame score picked the right games and adjust the weights.

## Site map and pages

The home page is Tonight, the Watch Score slate, for most of the season and the tournament page in March. Ratings, conference, team and player pages are the KenPom/CTG core underneath.

**Which day it opens on.** Today in ET. After midnight it stays on last night until that day's last game ends, by the live feed (or tip times for games the feed doesn't follow), and changes by 5 AM at the latest; a page already open changes at 5 AM or on reload (`stillOn` in `site/lib/clock.mjs`). Games keep the date they tipped off.

**Live scores.** On the current day the Scoreboard reads `/api/live` while the page is visible, every minute when a listed game is on or about to start, every 15 minutes while others are still to come, and not at all once every game is over: a Netlify function (`site/netlify/functions/live.mjs`) that fetches ncaa.com's D1, D2 and D3 scoreboards through the henrygd API, which a browser can't read directly, and returns state, score, period and clock by ncaa.com game id (`nid` in `tonight/{date}.json`). The CDN keeps each answer for 45 seconds, so upstream load doesn't grow with visitors. The scoreboards are read two at a time with retries, because the feed turned away part of every burst of six (found Dec 29, 2026: a division or two went missing after 8 PM ET). If one still fails, `missing` and `why` name it, and the page keeps those games' last scores for up to 5 minutes. Games show their live score and clock, and the final as soon as ncaa.com posts it; the Postgame block still waits for the nightly run. "On now" uses the feed, and falls back to tip times when it isn't available.

**Game and team pages.** The same feed (`useLiveLines`, read only when the game or one of the team's games is today's) puts the live score, clock and win probability on the game page, and on the team page in a strip above the tabs, the Overview lists and the Schedule. Records, ratings and box scores still update overnight.

**Switch now.** Live cards show a win probability (`win_prob` in `pipeline/pbp.py`, mirrored in `site/lib/live.js`). A game with 8 minutes or less left, or in overtime, whose trailing team still has at least a 20% chance is outlined and listed at the top of the Scoreboard, best Watch Score first. On 12,000 games from 2024-26 the rule flags 43% of games for about 4 minutes; 60% of those finish within 5 points or in overtime (base rate 30%). A 5-minute window was more selective (35%, 70%) but too short given the feed's delay. Between divisions there is no projection, so the flag uses an even spread and no percentage is shown.

**On now** ranks by live Excitement (Watch Score until five minutes in, or by choice), so it reads play-by-play for every live game: three at a time, every four minutes off screen.

**Live Excitement.** Live D1-D3 games with a Watch Score show their projected final Excitement on the Scoreboard card and game page from five minutes in. `/api/pbp?id=` (`site/netlify/functions/pbp.mjs`) reads one game's play-by-play and returns the score timeline and style counts; the browser asks only for live games on screen, every two minutes, and the CDN keeps each answer 100 seconds. `site/lib/excite.mjs` projects the rating: swing so far plus the swing still expected from this win probability and time left, Style so far blended with pregame Style, and pregame Q and Stakes. The scale comes from `excitement/live.json`. Accuracy: `reports/phase5/live-excitement.md`.

Netlify costs (credit plan): each production deploy is 15 credits, far more than the live feed, so site changes are pushed in batches.

**Navigation:** The site header links to the Scoreboard. Games, Team Ratings, Conferences, Players, kept short to leave room for tournament mode. Games opens a menu on hover (or tap): Scoreboard (`/`) and Best Games. Team Ratings opens the ratings table; a blue Ratings / Four Factors switch beside the division picker swaps the whole page, keeping the region, conference and team-search filters until they're cleared or the division changes, so it looks different from the gold filter buttons.

| Route | Page | What's on it |
| --- | --- | --- |
| `/` | Scoreboard, titled Today's Games (called Tonight elsewhere in this document) | Date navigation with previous and next arrows like watchingbaseball.com. Games ranked by Watch Score with division filter, tags and TV source. Final scores and Excitement after the games. Each game is one card: status (tip time and TV until it's final), teams and tags; for finals a Postgame block (Excitement, Drama, Style; each team's ORtg and the possessions, with percentiles within the division this season); and a Pregame block (Watch Score, Quality, Style, Stakes; projected winner, win probability, possessions). One link per card: Result after the game, Matchup before. The blocks stack under the teams on small screens. |
| `/{div}/excitement/` | Best Games | The Excitement archive: every final this season with Excitement, Quality, Style, Stakes, lead changes, longest run and the pregame Watch Score; period, conference and team filters; a panel showing average Excitement by Watch Score band, with correlations for all of Excitement and for the predicted parts alone (closeness and style). Data: `excitement/{div}.json`. |
| `/[div]/ratings` (d1, d2, d3) | Ratings | KenPom-style table: Rk, Team, Conf, W-L, AdjEM, AdjO, AdjD, AdjT, Luck, SOS, NCSOS, each with its rank, plus a 30-day trend sparkline. Conference multi-select filter, sortable columns, percentile shading, an as-of date picker reading `ratings_daily`. |
| `/[div]/factors` | Four Factors | Every team's four factors on offense and defense, with percentile chips; season / last 10 / conference-only and adjusted / raw toggles |
| `/[div]/players` | Players | Division leaderboard (40%-of-minutes and shooting minimums on by default, each can be switched off), filterable by conference, class and position |
| `/[div]/conferences` | Conferences | Conferences ranked by average AdjEM, with best team, worst team and projected champion |
| `/[div]/conf/[slug]` | Conference | Standings, projected final standings with title and seed odds, conference-only four factors, the conference tournament bracket simulation in late February |
| `/team/[slug]` | Team | Tabs: Overview, Four Factors, Players, Schedule (see Design details) |
| `/game?id=` | Game | Matchup view before the game; box score and actual vs. expected four factors after (see Design details) |
| `/tournament` | Tournament | See Tournament mode |
| `/methodology`, `/status` | Notes and data health | Numbered methodology cards (as on tournament.jfwiii.net). Last update time, coverage % by division, open data issues. |

**Build approach**

- The Next.js static export holds only the site's code and page templates. Netlify builds and deploys it only when the code changes, never nightly.
- Every page loads its data from nightly JSON under a configurable base URL (default: the repo's GitHub Pages address): `/ratings/d1.json`, `/teams/{slug}.json`, `/games/{id}.json`, and so on. Pages show a skeleton for the split second while data loads.
- Team and conference routes are generated from the team list at deploy time. A team new to a division falls back to `/team?slug=` until the next deploy.
- Sorting and filtering happen client-side. Shared components: `RatingsTable`, `FactorPanel`, `ContributionBars`, `MatchupMatrix`, `PercentileChip`, `PlayerTable`, `WatchCard`, `Sparkline`.

## Design details

### Look and feel

Pages are dense and numbers-first, in the tournament.jfwiii.net style: dark, as compact as KenPom's tables, with CTG-style percentile chips and a standard abbreviation on every stat.

- **Theme:** tournament.jfwiii.net's dark palette, fonts, uppercase section labels, numbered method cards and glyph markers (■ ● ▼ ★). Colors live in CSS variables, so a light theme is a small add-on later.
- **Numbers:** fixed-width digits, right-aligned. One decimal for ratings and percentages (eFG% 54.3), three for win probability only where it shows as a decimal. Each rank sits small and grey right after its value, KenPom-style.
- **Percentile color:** one colorblind-safe diverging scale, blue (bottom) → neutral grey (middle) → orange (top), never red/green. The scale follows what's good, not the raw number: a low TOV% shades orange.
- **Labels:** D1 / D2 / D3 as small pills; conference short names link to conference pages.
- **Definitions:** every column header shows its definition on hover or tap, all pulled from one glossary file so the wording never drifts.
- **Honesty about samples:** rank ranges appear on hover, and a team page notes when it has fewer than 5 in-division games. Text stays full brightness for every team; small samples are not greyed out (changed 2026-11-28 at the owner's request).
- **Stat names:** spelled out where the screen has room (Effective FG%, Turnover %, Offensive Reb %, Free Throw Rate, 3-Point Attempt Rate); abbreviated under 1020px, on the Players leaderboards and team schedules (to keep one header row) and in the densest tables.
- **Beta badge:** removed everywhere (2026-12-24).
- **Mobile:** sticky team or player column with horizontal scroll on wide tables; Tonight becomes a stack of cards.

### Stat names

Every stat uses the standard abbreviation, and these definitions feed the glossary file behind the hover text. Most are the KenPom/Oliver set. Floor% and the factor contributions are the less common additions that earn their place.

**Team**

| Abbrev | Name | Definition |
| --- | --- | --- |
| AdjEM | Adjusted efficiency margin | AdjO − AdjD: points per 100 possessions better than an average team in the division, neutral court |
| AdjO / AdjD | Adjusted offensive / defensive efficiency | Points scored / allowed per 100 possessions against an average division opponent |
| AdjT | Adjusted tempo | Possessions per 40 minutes against an average opponent |
| ORtg / DRtg | Raw offensive / defensive rating | Points scored / allowed per 100 possessions, unadjusted |
| eFG% | Effective field goal % | (FGM + 0.5 × 3PM) / FGA |
| TOV% | Turnover % | TOV / Poss |
| ORB% | Offensive rebound % | OREB / (OREB + opponent DREB) |
| FTr | Free throw rate | FTM / FGA |
| 3PAr | Three-point attempt rate | 3PA / FGA |
| 3P% · 2P% · FT% | Shooting percentages | Makes / attempts |
| AST% | Assist rate | AST / FGM |
| BLK% | Block % | Blocks / opponent 2PA |
| STL% | Steal % | Steals / opponent possessions |
| Factor contribution | Points per 100 from each factor | (Team factor − division average) × that factor's regression weight; the eight contributions (offense and defense) add up to roughly AdjEM |
| SOS · NCSOS | Strength of schedule | Average opponent AdjEM; all games · non-conference only |
| Luck | Luck | Actual wins − the sum of pregame win probabilities |

**Player**

| Abbrev | Name | Definition |
| --- | --- | --- |
| Min% | Minutes % | Minutes / (team minutes ÷ 5) |
| ORtg | Offensive rating (Oliver) | Points produced per 100 possessions used |
| Usg% | Usage | Share of team possessions he uses (FGA, 0.475 × FTA, TOV) while on the floor; KenPom's %Poss |
| %Shots | Shot share | Share of team FGA while on the floor |
| Floor% | Floor percentage (Oliver) | Scoring possessions / possessions used: how often he produces at least one point |
| eFG% · TS% | Shooting efficiency | TS% = PTS / (2 × (FGA + 0.44 × FTA)), the standard definition |
| ORB% · DRB% | Rebound % | Share of available rebounds grabbed while on the floor |
| AST% | Assist % | Share of teammates' FGM he assisted while on the floor |
| TOV% | Turnover % | TOV / (FGA + 0.44 × FTA + TOV) |
| BLK% · STL% | Block % · Steal % | Blocks / opponent 2PA · steals / opponent possessions, while on the floor |
| FC/40 | Fouls committed per 40 | PF × 40 / minutes |
| FTr · 3PAr | Rates | FTM / FGA · 3PA / FGA |

Phase 5 adds the play-by-play stats:

- **FD/40** (fouls drawn per 40 minutes)
- **Shot mix and FG%** at the rim, on 2-point jumpers and on 3s, plus transition share
- **On/off:** the team's ORtg, DRtg and net rating with the player on vs. off the floor. Each split shows its possession count so small samples are obvious, and only games whose PBP passes the substitution check are used.
- **BPM-style rating:** a box-score plus-minus estimate. It ships only if it projects next-season impact better than ORtg and Usg% together.

Individual box-score DRtg is left out on purpose. Beyond rebounds, blocks and steals, box-score defense is mostly noise, which is why on/off DRtg is the defensive number worth waiting for.

### Team page

The page opens on Overview. The Four Factors tab is the heart of the team page: offense and defense side by side with value, rank and percentile, then an Oliver-style breakdown of where the team's margin comes from.

- **Header strip** on every tab: team, division and conference pills, W-L, and AdjEM, AdjO, AdjD, AdjT with ranks.
- **Toggles:** Season / Last 10 / Conference, and Adjusted / Raw. Both change every number and percentile on the tab.
- **Factor panel:** offense on the left, defense (opponent values) on the right. Rows: Efficiency, eFG%, TOV%, ORB%, FTr. Each row shows value, rank of N and a percentile chip.
- **Where the margin comes from:** a diverging bar per factor, in points per 100 possessions vs. the division average, using the regression weights from the methodology. CTG doesn't show this; it turns the four factors into one picture of why a team is good.
- **Shooting and style strip:** 3PAr, 3P%, 2P%, FT%, AST%, BLK%, STL%, AdjT, each with a percentile chip.
- **Other tabs:** Overview (rating trend, last 5 results, next 3 games with Watch Scores), Players (see Player table), Schedule (each game with opponent rank, predicted vs. actual margin, and game-level four factors).

```
Team page — Four Factors tab (wireframe; values are placeholders)

┌ Team name  [D2] [Conf]            W-L · AdjEM · AdjO · AdjD · AdjT, each with rank ┐
[Season | Last 10 | Conference]                                  [Adjusted | Raw]

┌ OFFENSE ─────────────────────────┐  ┌ DEFENSE ─────────────────────────┐
│ Stat              Value Rk  Pctl │  │ Stat              Value Rk  Pctl │
│ Efficiency (AdjO)  ##.# ##  ████░│  │ Efficiency (AdjD)  ##.# ##  ███░░│
│ eFG%               ##.# ##  ███░░│  │ Opp eFG%           ##.# ##  ████░│
│ TOV%               ##.# ##  █░░░░│  │ Opp TOV%           ##.# ##  █░░░░│
│ ORB%               ##.# ##  ████░│  │ Opp ORB%           ##.# ##  ██░░░│
│ FTr                ##.# ##  ██░░░│  │ Opp FTr            ##.# ##  ███░░│
└──────────────────────────────────┘  └──────────────────────────────────┘

┌ Where the margin comes from (pts/100 vs. division average) ───────────────┐
│ Off eFG%                        |██████         (orange = adds to margin)   │
│ Off TOV%                     ███|                (blue = costs margin)       │
│ Off ORB%                        |████                                        │
│ Off FTr                         |█                                           │
│ Def eFG%                        |█████                                       │
│ Def TOV%                      ██|                                            │
│ Def ORB%                    ████|                                            │
│ Def FTr                         |██                                          │
│ The eight bars add up to roughly AdjEM                                       │
└──────────────────────────────────────────────────────────────────────────────┘

[ 3PAr | 3P% | 2P% | FT% | AST% | BLK% | STL% | AdjT ]  each with value + percentile chip
```

In the build, each grey bar becomes a value with its rank, and each chip fills to the team's percentile in the blue-to-orange scale.

### Game page: matchup view

The game page sets each offense against the other team's defense, factor by factor, as CTG does, and adds a projected value for this game.

- Two blocks: *Team A offense vs. Team B defense*, then the reverse.
- Rows: Efficiency, eFG%, TOV%, ORB%, FTr, 3PAr, Tempo.
- Each row shows: offense value and percentile chip · an edge marker (◀ or ▶) pointing at whichever side ranks higher · defense value and chip · **Projected** for this game, from the same additive model (division average + offense effect − defense effect).
- The row with the widest percentile gap is highlighted as "the matchup to watch." That same gap feeds the Unstoppable vs. Immovable tag.
- Above the blocks: projected score, win probability, projected possessions, and Watch Score with its component bars.
- After the game: box score, actual vs. projected for each factor (so you can see which factor decided it), and Excitement.

### Player table

The team Players tab and the division leaderboard share one table, laid out like KenPom's, with Oliver's skill-versus-workload view on top.

- **Columns:** Player · Cls · Pos · Ht · G · Min% · ORtg · Usg% · %Shots · Floor% · eFG% · TS% · ORB% · DRB% · AST% · TOV% · BLK% · STL% · FC/40 · FTr · FT% · 2P% · 3P% · 3PAr. Each shooting % shows makes-attempts underneath in grey.
- **Views:** Advanced (default) | Per 40 | Per game | Totals. Sorted by Min% by default; every column sorts.
- **Usage-efficiency chart** above the table: ORtg against Usg% for every rotation player, with dot size = Min%. It shows who carries the load and who is efficient only at low usage.
- Players under 10% of minutes collapse into a "Bench" row that can be expanded. The division leaderboard defaults to at least 40% of team minutes (can be switched off).
- Percentile chips compare each player with qualified players in the same division.

### Downloads

Every team and player table has a Download CSV button, and full-division files are published nightly for bulk use. Both cost nothing to serve.

- **Button:** exports the table exactly as shown, with current filters, sort, splits and toggles. It's built in the browser from data already loaded.
- **Bulk files** under the same data URL, refreshed nightly: `/csv/{season}/{div}/teams.csv` (ratings plus raw and adjusted four factors), `players.csv`, `games.csv` (one row per team-game box score) and `schedule.csv` (with predictions and Watch Scores).
- Column headers use the glossary abbreviations, and a `glossary.csv` beside them lists the definitions.
- Past seasons stay downloadable once they're backfilled. A Downloads link in the footer lists every file.

## Tournament mode

Tournament mode brings tournament.jfwiii.net into the site as a template that rebuilds itself. Brackets load automatically, and the 50,000-run simulation reruns every night, with no hand updates.

The saved tournament.jfwiii.net page is in `reference/tournament/`: the source for its sections, simulation logic and look.

**Status (2026-12-30):** built for D1 and D2 (`pipeline/tournament.py`, `/tournament/` and `/tournament/d2/`). Seeds and regions on the Scoreboard aren't built.

**Calendar** (owner, 2026-12-30; `site/lib/calendar.mjs`, by the visitor's clock in Eastern time, so no deploy is needed):

- **"Tournament" in the main navigation, and the pages themselves:** January 1 through September 30. The finished bracket stays up over the summer and comes down before the first game of the new season, so two seasons never overlap (owner). Games have started as early as October 25. Old links then say the section returns January 1.
- **Bracket Optimizer tab:** January 1 until noon on the first Thursday of the tournament (March 18 in 2027), when the big contests lock. Then it's gone until January 1, for past seasons too. The Round of 64 still opens on that Thursday with 76 teams (ncaa.com, checked 2026-12-30), but ESPN, CBS and NCAA hadn't published 2027 contest rules.

- **Before the bracket:** a projected field from the nightly bid simulation: each conference's likeliest champion, the best at-large candidates, and seeds from projected wins above bubble. In 2024-2026 that put 85% of D1 teams and 82% of D2 teams within one line of their real seed, given the real field.
- **2027 D1 format:** 76 teams, with 12 opening-round games among the 12 lowest automatic qualifiers and the 12 lowest at-large teams.
- **Past seasons:** `data/tournament/` holds finished tournaments with every stage. After the title game, save the season with `python -m pipeline.tournament --db cbb.sqlite --season 2027 --div d1` (and d2).
- **Matchup pages** (`/tournament/matchup/?div=&season=&a=&b=`): any two teams in the field, with notes, each four-factor matchup both ways, shot mix, key players and chances by round. Team and player numbers come from `tournament/teams/{div}-{season}.json` (`pipeline/profiles.py`); the sentences from `site/lib/matchup.mjs`, which avoids repeating a phrase on a page. Shot mix is left out of 2025-26: about 9% of that season's shots, nearly all misses, have no location.
- **Bracket optimizer** (D1): the bracket most likely to win a pool of a given size and scoring, with overrides. Public picks are our estimate (`reports/phase5/bracket-optimizer.md`).
- **Lineup news:** `data/availability.csv`, one row per player with a status, dates and a source. A player counts at half his estimated value. The page shows both sets of odds with a With/Without switch, only when a listed player's team is in the field. Lineups are never guessed from box scores (`reports/phase5/absences.md`). With lineup news on, the notes leave out anyone listed out, doubtful or questionable and add a sentence about the absence (or the return) when he averages 10 minutes or more.
- **March news scan:** between Selection Sunday and the first game, search news for every team in the field for players out, doubtful or returning; record each with its source, and check it again before each round. Official NCAA availability reports take priority if they return for 2027.

- **Conference tournament week (late February to Selection Sunday):** each conference page gets a bracket simulation with title and auto-bid odds. Tonight ranks tournament games higher through the Stakes component.
- **Home page:** `/` stays the Scoreboard during the tournament; no switch-over (owner, Dec 31). Games in conference tournaments and the NCAA tournaments show each team's seed there, plus the region for NCAA games.
- **D1 tournament:** keep the existing sections (Methodology, Team Probabilities, Full Bracket, Path Analysis, TV Guide) and the stage selector. Build with the 35% KenPom / 25% Torvik / 25% site / 15% Massey composite and show the site's own AdjEM as a comparison column. TV Guide matchup matrices use the site's own adjusted factors.
- **D2 tournament:** the same template at `/tournament/d2`, with the D2 field of 64 in eight regions. The simulation gives home court to regional hosts. The composite is the site's own AdjEM blended with Massey.
- **D3:** the same template, only if D3 passes Phase 0.
- **Value Report / public pick rates:** left out of the public build, as on the current public tournament site. A private flag can turn it back on. The optimizer shows only our own estimate of public picks, no outside pick data.
- **Regenerated by the nightly job:** sim results by stage, so the stage selector history is kept automatically.

## Operations

The main job runs at about 4:15 a.m. ET from November through early April, and a catch-up pass runs at about 10:15 a.m. ET. Everything is rebuilt from scratch each night and published as JSON, so the site is current by breakfast and stays at $0.

**Why those times**

- **4:15 a.m.:** the latest West Coast tips end around 1 a.m. ET, and games in Hawaii (Big West in D1; Hawaii-based schools in D2) can end near 3 a.m. ET. Box scores usually post within an hour of the final, so this leaves margin and still updates before morning.
- **10:15 a.m.:** D2 and D3 sports information directors often file box scores and corrections the next morning. This pass picks those up.
- **Who keeps the schedule:** a Netlify scheduled function (`site/netlify/functions/dispatch-pipeline.mjs`) starts the workflow at both times through GitHub's API, using a fine-grained token limited to this repo with Actions read/write. The workflow has no cron of its own: GitHub's fired hours late or not at all (Nov 28–29, 2026), and a late run could bump a queued backfill out of the one-at-a-time queue. Off-season, the function runs Monday mornings only.
- **Off the hour:** GitHub schedules can start late when load is heavy, and runs scheduled on the hour are the most crowded. So the schedule is `19 9,15 * * *` (UTC).
- **Daylight saving:** GitHub cron runs in UTC, so after DST starts on March 14, 2027 the runs move to 5:19 and 11:19 a.m. ET. That's still fine for the tournament.

**Running it**

- **Schedule:** the two daily runs from November to early April; the full schedule refreshes every Monday. From April to October it runs weekly for roster and schedule updates only.
- **Idempotent:** every write is an upsert keyed on source and source\_game\_id. Each run re-fetches the previous 3 days to pick up stat corrections, and each team-game box is overwritten whole.
- **Recompute:** all ratings, factors, predictions, simulations and Watch Scores are rebuilt every night. No incremental math to drift.
- **Validation, written to `game_quality`:** box totals must equal the final score; both team boxes present; possessions per 40 minutes between 50 and 130; a game listed twice is counted once. Once a week, games with open issues or no final score are asked for again (`reports/phase5/data-issues.md`). Failures are kept out of the rating fit until fixed and listed on `/status`.
- **Crosswalk:** `teams.csv` plus `team_aliases`. An unmatched team name fails the run into `unmatched.csv`, so new names get mapped instead of quietly becoming duplicate teams.
- **Storage:** the SQLite file is a GitHub Release asset (`db-latest` plus 14 dated backups), downloaded at job start and re-uploaded at the end. Raw PBP is bundled into one gzipped file per day, also a Release asset. Cloudflare R2 is the fallback if Releases get clumsy.
- **Publish:** the job writes the night's JSON and CSV to a `gh-pages` branch, force-pushed each night so git history doesn't grow, and GitHub Pages serves it. Netlify redeploys only when the site code changes.
- **Alerting:** a failed workflow emails the repo owner (GitHub default). Each run writes a summary to `ingest_runs`, shown on `/status`. Coverage below 90% for any division also fails the run on purpose.
- **Etiquette:** throttle to 2 requests/second per host, cache responses, and send a descriptive user agent.

**Operating cost: $0 a month, with a public repo**

| Service | Role | Allowance | Expected use | Added cost |
| --- | --- | --- | --- | --- |
| GitHub Actions | Nightly pipeline | Unlimited on public repos ([GitHub pricing](https://dev.to/kalemi/how-github-actions-pricing-works-m0o)) | Estimated 15–20 min/day in season | $0, and none of the account's private-repo Actions minutes |
| GitHub Releases | SQLite file + raw PBP archive | Free | Under 1 GB per season | $0 |
| GitHub Pages | Nightly JSON + CSV | Free for public repos | Tens of MB, replaced nightly | $0 |
| Netlify | Site code only | Free tier is enough: a few deploys a month, on code changes only | Free tier | $0 |
| Cloudflare R2 (fallback only) | Storage if Releases get clumsy | 10 GB, 1M writes, 10M reads/month, free egress ([R2 pricing](https://developers.cloudflare.com/r2/pricing/)) | 1–2 GB | $0 |
| Rating inputs for March | Tournament composite | KenPom's front-page ratings table, Torvik's data files and Massey are all free | Saved by hand and read by `pipeline/composite.py`; no automated pull (see Open questions) | $0 |

The repo is public so the pipeline's Actions minutes are unlimited and the nightly data can be served from GitHub Pages. Nothing in the repo is sensitive. Any keys live in GitHub Actions secrets, and the data is public on the site anyway. Keeping nightly data off Netlify also means the site never needs more than Netlify's free tier.

## Build phases

The goal is a working site as soon as possible. The first usable version ships before the ratings are fully tuned, and later phases improve it in place. There are no date targets. The one fixed deadline comes from the calendar: tournament mode has to be live before conference tournaments start in late February. Each phase ends with a gate that has to pass before the next one starts.

1. **Phase 0 — Coverage check:** the source test in Data sources, on Nov 16–22, 2026 plus one 2025–26 week.
   - Gate: a coverage report per division and week; D3 in or out; fallback parsers needed or not; cloud-IP check passed.
2. **Phase 1 — Current-season pipeline:** schema, crosswalk, ncaa.com ingester, validation, raw PBP archiving, nightly workflow, Release-asset storage, JSON and CSV publish to GitHub Pages. Load 2026–27 to date and backfill 2025–26, which the preseason prior needs.
   - Gate: 3 straight clean nightly runs with ≥ 98% box coverage in D1 and D2, and zero unmatched teams.
3. **Phase 2 — Working site (beta):** ratings with sensible default settings, four factors and their weights, predictions, Watch Score; the Ratings, Four Factors, Team and Tonight pages; CSV buttons; status page. A "beta" badge marks ratings as untuned.
   - Gate: live at cbb.jfwiii.net and updating every night.
4. **Phase 3 — Tuning:** backfill 2024–25; backtest harness; additive vs. log fit; tune on 2024–25, test on 2025–26, then re-tune on both; uncertainty bands; returning-minutes prior.
   - Gate: MAE, log loss, Brier and calibration plot reported per division; beats both baselines; D1 rank correlation of at least 0.95 with the 2026 tournament composite for the 68-team field, as of Selection Sunday. The beta badge comes off.
5. **Phase 4 — Rest of the site and tournament mode:** Players, Conferences with simulations, Game pages, methodology page, a Watch Score tuning pass after a week of real use of Tonight, conference tournament sims, D1 and D2 NCAA templates ported from tournament.jfwiii.net, and the D1 composite decision. Tournament mode has to be done before conference tournaments start.
   - Gate: a full dry run against the 2026 D1 and D2 brackets reproduces the live site's stage tables.
6. **Phase 5 — Play-by-play:** event parser per source format, `game_quality` PBP checks, garbage-time trimming in the ratings, shot-type and transition splits, FD/40, on/off ORtg / DRtg / net rating, the BPM-style rating (tested against ORtg + Usg% on next-season impact), post-game Excitement and the Watch Score archive.
   - Also: D2/D3 tip times. ncaa.com sometimes lists placeholder or outdated times (e.g. Christian Brothers @ Harding on 2026-11-28 listed at 4:00 PM ET; the school had 7:00 PM CT). Cross-check against school schedule pages (PrestoSports/Sidearm) alongside the PBP parsers. D1 times come via ESPN and are reliable.
   - Gate: on D1, PBP-derived points match the box score in at least 99% of games before any PBP stat is shown.

## Future work (parked for review)

Items raised during the build and deliberately left for later. Each has its evidence in `reports/`.

- **Watch links, D2 and D3 built January 2, 2027.** `data/streams.csv` (kept by hand, recheck each fall) and `pipeline/streams.py`; the link shows where the TV channel goes on cards, game pages and "Switch to this game". "($)" marks confirmed paid streams only (owner); the hover text says whether the rest are free or unconfirmed. Still open: costs marked blank in the list, and ten or so D3 schools with no known stream. Leave alone the sites that refuse automated requests. Details: `reports/phase5/watch-links.md`.
- **BPM-weighted returning talent in the preseason prior.** Returners' BPM lifts next-season team-rating R² from 0.678 to 0.699 (`reports/phase5/bpm.md`); the returning-minutes weight alone didn't help in Phase 3. Test it as a prior term in the backtest before next season.
- **Late-season recency.** Tested on D1 games from January 15 on (`reports/phase4/blowouts-recency.md`): favoring recent games strongly is worse, and mildly is a tie, as is limiting blowouts. Both stay off. A mild decay helped a little in 2026, so retest after the 2027 season.
- **Home underdogs.** After the conference-game adjustment, home teams given a 30–50% chance still win about 3.7 points more often than predicted (`reports/phase3/home-court.md`).
- **Player availability in predictions.** Game and team pages list missing and returning players (`pipeline/absences.py`), but regular-season predictions ignore them: guessing from box scores doesn't help enough (`reports/phase5/absences.md`). The tournament pages can use sourced news (`data/availability.csv`); extending that to regular-season games needs a reliable daily source.
- **Teams that changed division.** Past seasons file a team under its current division (West Florida, West Georgia, Saint Francis (PA), Azusa Pacific), so their old games count as cross-division. Only old-season replays are affected.
- **On/off.** Replaced by on-court ORtg / DRtg / net while bench samples are tiny; revisit late in the season when samples are larger.
- **Tip times, the rest.** School addresses and page reading fixed Dec 31 (`reports/phase5/tip-times-and-d3-regions.md`). What's left: schools that refuse automated requests (left alone) and a handful on PrestoSports or without a working address.
- **2024-25 play-by-play.** Parse the older feed's "lineup change" events (lineups) if a backtest needs that season.
- **D3 regions, yearly check.** In the region filters since Dec 31 (`region` in `data/conferences.csv`; `data/team_regions.csv` for the UAA, C2C and independents). Recheck against the 2026-27 prechampionship manual when it's posted, about February. No region strength table: D3 bids aren't tied to regions.
- **Opponent-adjusted player stats.** On the Players pages since Dec 31 as "Adjust for opponents", off by default, all divisions: PPG, ORtg, TS%, eFG% and FTr (`reports/phase5/opponent-adjusted.md`). Retest after the season with 2026-27 added; eFG% is borderline.

## Open questions

Settled so far, and now in Decisions locked: name, timeline, FT rate, D2 bid proxy, TV/stream source, women's basketball (later, via a `sport` column), Watch Score weights and tags, CSV downloads, the BPM-style rating in Phase 5, and a public repo with data on GitHub Pages.

- [x] **The D1 tournament composite.** Decided 2026-12-24: KenPom 35, Torvik 25, the site 25, Massey 15 (`reports/phase4/tournament-weights.md`). **Getting the ratings (checked 2026-12-23):** an automated pull won't work as planned. KenPom and Massey answer automated requests with a bot check, and Torvik's robots.txt disallows automated reading of its data files, so nothing here should scrape them. Routes that do work: KenPom's paid API ($95/year, reported to include past dates), Torvik's per-season daily zips (2010 on) downloaded by hand, and Massey's table saved by hand. The backtest can then use past seasons rather than one tournament. Raw third-party tables stay out of this public repo.

## Sources

- [henrygd/ncaa-api](https://github.com/henrygd/ncaa-api): ncaa.com route pattern, self-hosting and rate limits
- [SELECT \* — NCAA stats scraping blocked](https://buttondown.com/dwillis/archive/rails-against-the-machine/)
- [ESPN scoreboard `groups=50` for all D1 games](https://coderapp.vercel.app/answer/69953440)
- KenPom: [ratings explanation](https://kenpom.com/blog/ratings-explanation/), [methodology update](https://kenpom.com/blog/ratings-methodology-update/), [runaway margins](https://kenpom.com/blog/?p=267), [preseason influence](https://kenpom.com/blog/?p=473), [garbage time](https://kenpom.com/blog/?p=1921)
- Torvik: [T-Rank FAQ](https://adamcwisports.blogspot.com/p/every-possession-counts.html), [DBR forum summary of T-Rank's game control](https://forums.dukebasketballreport.com/forums/showthread.php?p=1124670)
- Costs: [Netlify credits](https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/how-credits-work/), [Netlify legacy plans](https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-legacy-plans/legacy-pricing-plans/), [GitHub Actions pricing explainer](https://dev.to/kalemi/how-github-actions-pricing-works-m0o), [Cloudflare R2 pricing](https://developers.cloudflare.com/r2/pricing/)
- [tournament.jfwiii.net](https://tournament.jfwiii.net) and [watchingbaseball.com](https://watchingbaseball.com): existing sites this builds on
