# D2/D3 tip times and D3 regions (2026-12-31)

Research first, then what was built from it at the end.

## Tip times

Each nightly run compares ncaa.com's time with the home school's schedule page for the next few days.
Since December 2 that has covered 1,559 games. The school's time was at least 15 minutes different, or ncaa.com had none, in 186 (12%).

From December 5 to 31, 1,186 of 1,597 D2/D3 home games (74%) were checked. 162 home schools were never matched to a game.
We hold an address for 147 of them; `tipcheck` (sample mode) asked each for its page on December 31:

| Result | Schools | Home games, Dec 5-31 | Fix |
| --- | --- | --- | --- |
| Refused (403) | 47 | 102 | None: leave them alone |
| Address doesn't answer | 30 | 73 | New address |
| Page not found (404) | 26 | 63 | New address, mostly general college sites |
| Loads, no schedule data | 26 | 61 | Mostly a bad path in our address (`/landing/index`, `/athletics`); at least 3 use Sidearm's newer layout without the data block, where times have to be read from the page |
| Loads with schedule data | 17 | 28 | Mixed: Shenandoah and Simon Fraser have no time zone here; Middlebury's home games weren't matched; some had no home game on a checked day |
| Server error (500) | 1 | 1 | New address |

So the main gap is old addresses in `data/team_sites.csv` (from ncaa.com's school pages), not PrestoSports as assumed.
Fixing addresses and the newer Sidearm layout could reach up to about 200 more games a month, for roughly 85% coverage. Some new addresses may refuse too.
53 of our D2/D3 addresses contain a path, which the schedule link is then wrongly added to.
The 15 schools with no address are mostly new or reclassifying members and the Puerto Rico schools.

## D3 regions

- **Source:** the NCAA's 2025-26 Division III men's basketball prechampionship manual, Appendix B (posted February 17, 2026). It files every sponsoring school under Regions I to X, by conference.
  https://ncaaorg.s3.amazonaws.com/championships/sports/basketball/d3/men/2025-26D3MBB_PreChamps.pdf
- **Whole conferences:** every conference sits in one region except the UAA and the Coast-to-Coast, which are split school by school. Independents are listed individually. No conference changed region between the 2024-25 and 2025-26 manuals.
- **This season:** the 2026-27 basketball manual isn't posted (last year's came in February). The 2026-27 site representative manual still seats the committee by Regions I to X. Other sports use different maps (softball and volleyball put the MASCAC in Region II, basketball in Region I), so they can't stand in.
- **New members:** a school that changed conference takes its new conference's region. Regent, JWU Charlotte and Azusa Pacific aren't in the list and need an assignment.
- **What regions mean in D3:** not the same as D2. At-large bids are chosen nationally, with no quota or limit per region, and the bracket isn't built from the regions. The men's committee's June 2026 report also records the end of the Regional Advisory Committees from 2026-27. Whether regional rankings are still published this season wasn't confirmed.
- **So:** a region filter is worthwhile. The D2 "region strength" table isn't, since it is about eight bids per region.

## Built (2026-12-31)

- **Addresses:** 85 added or corrected in `data/team_sites.csv`. Each was accepted only if its page lists the same game dates as our schedule.
- **"At" in a school's name:** home games of eight schools (Texas at Tyler, Arkansas at Monticello, Maine at Farmington and others) were read as road games, so never checked. Fixed.
- **Newer Sidearm layout:** read from the game cards (Millersville, St. Cloud State, UC Santa Cruz); every remaining game matched.
- **Refusals:** a site that refuses or doesn't answer is now asked once a run, not three times.
- **Still unread:** the schools that refuse (several more turned out to, once at the right address), Pitt-Bradford, VTSU Johnson, Penn State Brandywine and the Puerto Rico schools.
- **Regions:** of the 294 D3 schools matched to the manual by name, 291 get the same region from their conference; New England College, Marywood and Alfred State changed conference this season and take the new one's. Regent, JWU Charlotte and Azusa Pacific were placed in 6, 6 and 10, as in the NCAA's 2026-27 volleyball manual.
