import Link from "next/link";
import MethodCard from "../../components/MethodCard";

export const metadata = { title: "Methodology · jfwiii.net College Basketball" };

const Rows = ({ rows }) => (
  <table className="mtab"><tbody>{rows.map(([a, b]) => <tr key={a}><th scope="row">{a}</th><td>{b}</td></tr>)}</tbody></table>
);

// [section, id, [[title, lead sentence, details, id]]]
const SECTIONS = [
  ["Ratings & Predictions", "ratings", [
    ["Team ratings", "Ratings numerically represent the number of points that a team is better or worse than an average team in its division, per 100 possessions.",
      <><p>Each rating accounts for who a team played and where. The three divisions are rated separately, and games against other divisions count toward records only. Every rating has a margin of error: hover over or tap a team&apos;s rank to see its likely range.</p>
        <Rows rows={[["Margin", "Off minus Def: the overall rating"], ["Off", "Points scored per 100 possessions"], ["Def", "Points allowed per 100 (lower is better)"], ["Tempo", "Possessions per 40 minutes"]]} />
        <p>All four are against an average opponent on a neutral floor. Some pages call them AdjEM, AdjO, AdjD and AdjT.</p>
        <p><b>What&apos;s a good Margin?</b> An average team is 0. The best tenth of a division starts in the low 20s in D1, the mid-teens in D2 and the high teens in D3. Compare teams only within a division.</p></>],
    ["How accurate is it?", "We picked the winner in 72% of games last season.",
      <><Rows rows={[["Picking winners", "Always taking the home team would have gotten 60%, and going by the previous season's final ratings, 67%."], ["Predicted margins", "Off by about 9 points on average. College games swing widely: always predicting a typical home win would have missed by 12."], ["Win percentages", "Teams we gave a 70–80% chance won about 74% of the time. So roughly one in four of those favorites lost, as expected."]]} />
        <p>Based on 14,724 games across all three divisions in 2025–26, each predicted using only earlier games.</p></>, "accuracy"],
    ["Luck and schedule", "Three columns on the Ratings table that put a team's record in context.",
      <Rows rows={[["Luck", "Wins above or below what our predictions expected. A high number usually means close or surprising wins."], ["SOS", "Strength of schedule: the average Margin of the division opponents it has played. Higher is tougher."], ["NCSOS", "The same, for nonconference opponents only"]]} />],
    ["Last season's role", "Early on, a rating leans on last season. Its own games take over as they add up.",
      <p>Each team starts from 75% of last season&apos;s final rating, with the rest pulled toward its conference&apos;s average. After that, every game this season counts about equally, and full margins count. We tested giving less weight to older games and to blowouts, and both made predictions worse.</p>],
    ["Home court", "Worth roughly 2 to 3 points a game, depending on the division.",
      <p>The edge is measured from each division&apos;s own games and is the same for every team in it. Neutral-site games get none.</p>],
    ["Game predictions", "The predicted margin is the gap between the two ratings, plus home court, at the pace both teams usually play.",
      <p>In conference games we shrink the gap by 6%, because teams that know each other play a little closer than their ratings suggest. The win chance comes from how far real results tend to stray from the prediction. Predictions are locked before tipoff and never changed afterward.</p>],
    ["Four factors", "The four things that decide most games, on offense and defense.",
      <><Rows rows={[["eFG%", "Shooting, with a made 3 counting 1.5 times"], ["TOV%", "Turnovers per possession"], ["ORB%", "Share of its own misses a team rebounds"], ["FTr", "Free throws made per shot attempt"]]} />
        <p>We show each one as is and adjusted for opponents. How much each factor matters is worked out separately for each division, and that drives the &ldquo;where the margin comes from&rdquo; chart.</p></>],
    ["Season projection", "Every remaining game is played out 10,000 times each night.",
      <p>Each run also lets every team turn out somewhat better or worse than its rating, which keeps the ranges honest. Tested from late December 2025, the 80% range held 78–80% of final records. Projected records cover the regular season only.</p>],
  ]],
  ["Tournament", "tournament", [
    ["Tournament odds", "Each simulated season also plays the conference tournaments and fills the NCAA field.",
      <><p>Conference champions get the automatic bids. The rest go to the best results: a team&apos;s wins compared with what a bubble team would have won against the same schedule. D2 bids are filled region by region.</p>
        <p>The label goes by a team&apos;s chance of getting in <em>without</em> winning its conference tournament:</p>
        <Rows rows={[["Lock", "99% or more"], ["Near-Lock", "90–99%"], ["Solidly In", "70–90%"], ["On the Bubble", "30–70%"], ["Outside Looking In", "10–30%"], ["Must Win Conference Tournament", "Under 10%"]]} />
        <p>Checked as of December 23 in each of the past four seasons, all 99 Locks and Near-Locks made it, as did 124 of 147 Solidly In teams. Three of those seasons helped set the model, so expect it to do a little worse on new ones.</p>
        <p>D3 odds are less certain than the others. In the one season not used to build the model, they were noticeably less accurate.</p>
        <p>Odds end on selection day: March 1 in D3, March 7 in D2 and March 14 in D1.</p></>, "tournament-odds"],
    ["The projected bracket", "Until the real D1 and D2 brackets come out, the Tournament pages use our best guess at the field.",
      <p>It takes each conference&apos;s likeliest champion, then the best at-large candidates. Seeds follow the same results measure as the bids, with a small nudge for rating in D1. D2 teams are seeded within their region. D3 has odds and labels but no bracket pages, because its tournament isn&apos;t seeded and ncaa.com doesn&apos;t name its regions.</p>],
    ["Bracket simulation", "We play the whole bracket 50,000 times and count how often each team gets to each round.",
      <p>Ratings will shift before Selection Sunday, so the projected bracket allows for a wider range of outcomes. Once games begin, the odds update after each round, and you can look back at what they were earlier. In D2, the top seed gets home court in its regional.</p>],
    ["The ratings blend", "For the real D1 bracket, we combine four rating systems instead of relying on ours alone.",
      <><Rows rows={[["KenPom", "35%"], ["Torvik", "25%"], ["Ours", "25%"], ["Massey", "15%"]]} />
        <p>In the 2021–2026 tournaments, any sensible blend beat KenPom alone. The blend is set on Selection Sunday, then moves with our own rating. The D2 bracket will be half ours and half Massey&apos;s, since KenPom and Torvik cover only D1. Until then, both use only ours.</p></>],
    ["Lineup news in the tournament", "Confirmed injury news can move a team's tournament odds.",
      <p>It counts at half of what the player&apos;s numbers say he&apos;s worth, because in past seasons teammates made up the rest. We use sourced reports only, never a guess from a box score. Regular-season ratings and predictions aren&apos;t adjusted.</p>, "lineup-news"],
    ["Bracket Optimizer", "Finds the bracket most likely to win your pool, which isn't always the likeliest bracket.",
      <p>It plays the tournament thousands of times, fills in brackets the way the public usually picks, and looks for the one that finishes first most often. The public&apos;s picks are our estimate, not a live count. It closes when the big contests lock.</p>],
    ["Seeds", "The gold number before a team's name is its seed. The # number is its rank in our ratings.",
      <p>Seeds appear only on conference and NCAA tournament games. ncaa.com doesn&apos;t list them for D2 and D3 conference tournaments, so we work them out from the standings and the pairings, and leave them off when more than one answer fits. The D3 NCAA tournament isn&apos;t seeded.</p>],
  ]],
  ["Watch Score & Excitement", "watch", [
    ["Watch Score", "How much a game is worth watching, before it's played. 50 is a typical game, and 100 is the top.",
      <><Rows rows={[["Quality 35%", "A close game between good teams. A quarter of the closeness counts whoever is playing; the rest depends on how good they are."], ["Style 35%", "Mostly how fast and high-scoring it should be. A fifth is for teams with unusual or clashing styles."], ["Stakes 30%", "How much the result could change either team's chances at a conference title, an NCAA bid or a top seed."]]} />
        <p>A top seed means No. 4 or better in D1, No. 1 in the region in D2 and the top 16 in D3. Stakes reach 100 when those chances would move by 35 points or more in all. Every NCAA tournament game gets the full 100, because the loser&apos;s season is over, and so do nearly all conference tournament finals. Hover over or tap any of the three numbers to see why a game scored that way.</p>
        <p>We combine the three, then put the result on a fixed scale like a grading curve, set from games across the whole 2025–26 season. So the three numbers don&apos;t average out to the score, but the scale never changes which game ranks higher.</p>
        <p><b>What&apos;s a good score?</b> A typical game is 50. The best tenth start in the high 60s, and only about one in a hundred reaches the mid-80s. November and December run a little lower, and NCAA tournament games are usually in the 60s, 70s and 80s.</p></>, "watch-score"],
    ["Excitement", "How good the game turned out to be: the Watch Score formula and scale, using what actually happened.",
      <><p><b>Quality</b> uses how much the result was really in doubt, from how far each team&apos;s chance to win swung during the game. Late swings count the most.</p>
        <p><b>Style</b> uses the game&apos;s actual pace, scoring, threes, dunks and fast breaks.</p>
        <p><b>Stakes</b> and team strength stay as they were before the game. Quality and Style are measured against every game of 2025–26. Games between divisions have no Watch Score, so they get only Style.</p></>, "excitement"],
    ["Live scores", "Scores come from ncaa.com about once a minute and run a minute or two behind.",
      <p>The live win chance uses the score, the time left and the pregame prediction. We suggest switching to a game when 8 minutes or less are left, or it&apos;s in overtime, and the trailing team still has at least a 20% chance. Over two past seasons, 60% of those games finished within 5 points or in overtime, against 30% of all games.</p>],
    ["Live Excitement", "Where a game's Excitement rating is heading, starting five minutes in.",
      <p>It combines what has happened so far with what usually still happens from that score and time. On 1,664 games in December 2026, it missed the final rating by about 10 points five minutes in, 6 at halftime and 3 with five minutes left. The overnight update sets the final number. On the Scoreboard, &ldquo;On now&rdquo; puts the highest live Excitement first. A game without a live rating goes by its Watch Score.</p>, "live-excitement"],
  ]],
  ["Players", "players", [
    ["BPM", "Box plus-minus: how many points per 100 possessions a player adds over an average player.",
      <p>Each number in the box score is worth what it has meant to winning (a made 3 is +1.7, a turnover −1.0), compared with other players at his position. Each team&apos;s players are then adjusted so that together they match the team&apos;s rating. Among regulars, 0 is typical, about +6 is the best tenth and +11 or so is the best one in a hundred. BPM predicts next season&apos;s team strength better than ORtg and usage do. <a href="https://github.com/jfwiii/cbb/blob/main/reports/phase5/bpm.md">Read the full report</a>.</p>],
    ["ORtg, usage and TS%", "Three common stats for how well, and how much, a player scores.",
      <Rows rows={[["ORtg", "Points he produces per 100 possessions he uses, counting assists and offensive rebounds"], ["Usg%", "Share of his team's possessions he uses while on the floor. An even share is 20%."], ["TS%", "Shooting efficiency with 3s and free throws counted"]]} />],
    ["Shot types and on-court numbers", "These come from play-by-play, and only from games where it matches the box score.",
      <p>At the rim means layups, dunks and tip-ins. Transition means a shot within 8 seconds of a defensive rebound or steal. On-court numbers show how the team does while a player is on the floor, so they also reflect his teammates and opponents. Leaving out garbage time made predictions worse, so every minute counts.</p>],
    ["Opponent-adjusted player stats", "The Players pages can adjust PPG, ORtg, TS%, eFG% and FTr for the defenses a player has faced and for home court.",
      <p>Scoring against tough defenses counts for more, and against weak ones for less. Games outside the division count as they are, and the unadjusted stats are always the default. Over three seasons, the adjusted first-half stats were somewhat better at predicting the second half, though not by much in D2. Other stats didn&apos;t improve or hardly moved. BPM already accounts for schedule.</p>, "opponent-adjusted"],
    ["Missing players", "Game and team pages list regulars who sat out lately or just came back.",
      <><p>That means players averaging 20 or more minutes who missed their team&apos;s latest games (up to 11 in a row), or who returned within the last two games after missing three or more. It comes from box scores, so it shows who didn&apos;t play, not why.</p>
        <p>Teams missing such a player fell short of our prediction by about 0.3 points if he played 20–25 minutes and 1.3 if he played 30 or more. Regular-season ratings and predictions aren&apos;t adjusted for it. Tournament odds count <a href="#lineup-news">confirmed news</a> only.</p></>],
  ]],
  ["Data & Testing", "data", [
    ["Where the data comes from", "ncaa.com's scoreboards, box scores and play-by-play for every D1, D2 and D3 game.",
      <p>Everything updates early each morning, with a late-morning catch-up. ESPN is a second check on D1 and supplies neutral sites and TV. A gold * next to a tip time means it came from the home school&apos;s own schedule page because ncaa.com listed a different time.</p>],
    ["Watch links", "D2 and D3 games that aren't on TV link to the home school's stream.",
      <p>The list is kept by hand, one stream per conference plus the schools that run their own. ($) means we&apos;ve confirmed it takes a subscription or a single-game pass. Streams without it are either free or unconfirmed, and hovering over the link says which. Conference tournaments can charge separately. Some schools post a new link for each game, so we point to their schedule. Neutral-site and NCAA tournament games get no link, and neither do the few schools where we found no stream.</p>],
    ["Checking the box scores", "A game has to add up before it counts in the ratings.",
      <p>Both teams need a box score, the points must match the final, the number of possessions must be believable, and duplicates are dropped. Games that fail don&apos;t count until they&apos;re fixed: we ask ncaa.com for them again every week, and list them on the <Link href="/status/">status page</Link>.</p>],
    ["How we test it", "Nothing goes into the ratings or predictions unless it holds up on past games, each predicted only from earlier ones.",
      <><p>Settings were chosen on 2024–25 and then tested on 2025–26. Some ideas that sound right didn&apos;t help:</p>
        <Rows rows={[["Favoring recent games", "Strongly was worse; mildly made no difference"], ["Limiting blowouts", "Worse, or no better at the mildest setting"], ["Skipping garbage time", "Worse"], ["Guessing lineups", "Assuming the last game's lineup gave no real gain"]]} />
        <p>As an outside check, our order of the 68-team D1 field on Selection Sunday 2026 nearly matched a blend of KenPom, Torvik and Massey.</p></>],
  ]],
];

export default function Methodology() {
  return (
    <>
      <div className="sh"><div className="st">Methodology</div><div className="sd">How the numbers on this site are made, in plain terms.</div></div>
      <nav className="mjump" aria-label="Sections">{SECTIONS.map(([t, id]) => <a key={id} className="fb" href={`#${id}`}>{t}</a>)}</nav>
      {SECTIONS.map(([section, sid, entries]) => (
        <section key={sid} id={sid} className="msec">
          <h2 className="h2">{section}</h2>
          <div className="mcards">{entries.map(([t, lead, body, id]) => (
            <MethodCard key={t} id={id} title={t} lead={lead}>{body}</MethodCard>
          ))}</div>
        </section>
      ))}
    </>
  );
}
