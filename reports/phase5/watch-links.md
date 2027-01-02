# Watch links for D2 and D3 games: scope

January 2, 2027. The research below came first; what was built for D2 is at the end. None of the 737 D2 and D3 games from January 3 to 9 has a TV listing on the site.

## What's out there

**School schedule pages often name the link per game.** Harding's has a "Watch Video" link on every upcoming home game. All of them go
to one page, the Harding Sports Network, and the road game at Henderson St. links to Henderson's YouTube channel. So one shared page is
normal and useful; it doesn't have to be a separate link per game. `pipeline/tips.py` already reads these pages for about three in four
D2 and D3 home games to check tip times. How many carry a video link is not known: only Harding's was read.

**Who streams, and what it costs, is mostly settled by conference, and the home team's stream is the one to use.**

| D2 conference | Stream | Cost |
|---|---|---|
| CIAA, Conference Carolinas, PSAC | Conference network (Hudl) | Free |
| MEC | Conference network | Free live, paid replays |
| GAC: Arkansas Tech, Ark.-Monticello, East Central, Okla. Baptist, Southeastern Okla., Southern Ark., Southern Nazarene | GAC Sports Network | Paid |
| GAC: the other five | Each school's own | Ouachita free (YouTube); Harding free (owner); Henderson St. on YouTube; two to check |
| GLIAC, G-MAC, Gulf South, Lone Star, NE10, SAC | FloCollege | Paid; replays free after 24 hours |
| GLVC, MIAA, NSIC, RMAC | Conference network | Paid |
| SIAC | Conference network (Hudl) | Not stated |
| CACC, CCAA, ECC, GNAC, Pacific West, Peach Belt, Sunshine State | To look up | |

The listed costs come mainly from a football viewing guide, so basketball needs confirming with each conference. Conferences with a
known cost host about 70% of next week's D2 games; about 60 of 320 are in the free ones.

D3 is mostly unknown: FloCollege has at least 12 of its 44 conferences (the ASC, SAA and USA South among them). Most of the rest still
have to be looked up, conference by conference.

Sources: d2football.com 2026 viewer's guide; greatamericanconference.com and obutigers.com, August 21, 2026; flocollege.com 2026-27
announcement; flosports.tv releases on the ASC, SAA and USA South; hardingsports.com schedule page.

## Proposal

1. **A hand-kept list** (`data/streams.csv`): platform, link and free or paid for each conference, with school exceptions. About 67
   conferences, checked once before each season.
2. **The home school's own link** from its schedule page when there is one, since it goes closer to the game. The list still decides
   free or paid. Read on the nightly visit already made for tip times, so no extra requests.
3. **On the site:** where the TV channel goes, "Watch: Harding Sports Network (free)" or "FloCollege (paid)". If only the link is
   known, show it without a price. If neither is known, nothing. Filter for free games later if wanted.
4. Neutral sites and tournaments get no link unless the school's page has one.

Start with the D2 list, because it is the quickest gain, then the schedule-page links, then D3.

## Built for D2 (January 2, 2027)

The list covers all 23 D2 conferences and links to the home school's own page where its network has one. All 320 D2 home games from
January 3 to 9 get a link: 66 free, 189 paid, 65 with no cost shown.

| Conference | Stream | Cost | Basis |
|---|---|---|---|
| CCAA, ECC | FloCollege | Paid | FAQs on the conference sites |
| GLIAC, G-MAC, Gulf South, Lone Star, NE10, SAC | FloCollege | Paid | FloCollege's conference pages and the football guide |
| GNAC, MIAA, RMAC, GAC (seven schools) | Conference network | Paid | The network's own purchase or help page, 2026-27 |
| GLVC, NSIC | Conference network | Paid | Football guide |
| Mountain East | Mountain East TV | Free live | Conference announcement, 2026 |
| CIAA, Conference Carolinas, PSAC | Conference network | Free | Football guide; the networks have no purchase page |
| CACC, PacWest, Peach Belt, SIAC, Sunshine State | Conference network | Not shown | No purchase page, but nothing says free either |
| Harding, Ouachita, Henderson St. | Their own | Free | Site owner; YouTube channels |
| Northwestern Okla., Southwestern Okla. | Hudl, Wright Media | Not shown | Links on the school schedules |

Conference tournaments can be sold separately (Conference Carolinas and the Peach Belt charged in 2026), so tournament games are never
marked free. Per-game links from school schedule pages weren't needed for D2, because the list already reaches each school's page.

## Built for D3 (January 2, 2027)

408 of the 417 D3 home games from January 3 to 9 get a link: 120 paid, 45 free, 243 with the cost not confirmed.

- **FloCollege, paid (14 conferences):** AMCC, ASC, CUNYAC, Landmark, Little East, NEWMAC, NWC, OAC, ODAC, SAA, SCAC, SCIAC, UAA, USA
  South. FloCollege says it has 14 D3 partners, and these are the ones on its conference list.
- **Conference networks (16):** American Rivers, Atlantic East, CCIW, Centennial, CNE, Empire 8, both MACs, MASCAC, MIAC, Midwest, NCAC,
  NESCAC, PAC, UMAC, WIAC. None has a purchase page. CNE (Endicott's announcement) and Empire 8 (the conference, 2024-25) say free; the rest
  say nothing, so they stay unconfirmed. American Rivers and MIAC charge for some playoffs.
- **School by school (the other 14):** each school's usual link on its conference's men's basketball schedule, November to February, home games
  only. YouTube counts as free. Thirteen or so schools post a new link for every game, so theirs goes to the school's schedule page.
- **Not found:** Azusa Pacific, Blackburn, Johnson & Wales (Charlotte), Lesley, Lyon, MUW, New England College, Plattsburgh St., Regent, VTSU
  Johnson, Westminster (MO).

The GNAC, MASCAC, SUNYAC and C2C sites refuse automated requests and were left alone. Their schools' links come from other conferences'
schedules, often from a single game, so those are the likeliest to be wrong. All 158 links on hosts that could be read open the right
school or conference; the others (YouTube, Hudl, school sites) were not opened.

The site shows "($)" for paid and nothing otherwise.
