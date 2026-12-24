export const metadata = { title: "Methodology · jfwiii.net College Basketball" };

const STEPS = [
  ["Data", "Every D1, D2 and D3 game from ncaa.com's scoreboards, box scores and play-by-play, pulled nightly at about 4:19 a.m. ET with a 10:19 a.m. catch-up. ESPN cross-checks D1 and supplies neutral sites and TV."],
  ["Validation", "Box totals must match the final score, both team boxes must exist, possessions must be plausible, and duplicates are dropped. Failing games stay out of the ratings and are listed on the status page."],
  ["Ratings", "For each division separately, a ridge regression fits points per 100 possessions = average + offense − opponent defense + home court. Games against other divisions count toward records only. Every rating carries an uncertainty band."],
  ["Shorthand", "On matchup pages, Margin, Off, Def and Tempo are the adjusted ratings: AdjEM (Off − Def), AdjO (points scored per 100 possessions), AdjD (points allowed per 100) and AdjT (possessions per 40 minutes), all against an average opponent on a neutral floor."],
  ["Early season", "Each team starts from 75% of last season's final rating, the rest pulled toward its conference mean, and its own games take over as they accumulate. Every game this season counts about equally, and full margins count: in the backtest, discounting older games or blowouts predicted worse."],
  ["Predictions", "Possessions come from both teams' adjusted tempo, the margin from the AdjEM gap plus home court, and the win probability from a normal curve fit to each division. Predictions are frozen before tip."],
  ["Four factors", "eFG%, TOV%, ORB% and FTr (FTM / FGA), raw and opponent-adjusted. Each division gets its own weights from a regression of efficiency on the factors; they drive the 'where the margin comes from' chart."],
  ["Play-by-play", "Shot zones, transition, fouls drawn and on-court ratings come from ncaa.com's play-by-play, used only for games whose parsed points and field goals match the box score. At the rim = layups, dunks and tip-ins; transition = shots within 8 seconds of a defensive rebound or steal. On-court ratings (the team's offense, defense and net rating while a player is on the floor) split the team's possessions by minutes and use only games whose substitutions replay cleanly. Trimming garbage time was tested and made predictions worse, so ratings count full games."],
  ["BPM", "Box plus-minus: points per 100 possessions a player adds over an average player. Each box-score event is valued by how it relates to team results across all divisions (a made 3 is worth +1.7, a turnover −1.0), applied to the player's rates relative to his position, with rebounds shared with teammates; then each team's ratings are adjusted so their minutes-weighted total equals the team's margin. It predicts next-season team strength better than ORtg and usage (reports/phase5/bpm.md)."],
  ["Season projection", "Every remaining scheduled game is played out 10,000 times each night. Each run also lets every team turn out somewhat better or worse than its rating, which keeps the ranges honest: tested from late December 2025, the 80% range held 78-80% of final records. Regular season only; conference tournaments are covered next."],
  ["Tournament odds", "Each simulated season also plays out the conference tournaments and fills the NCAA field. Champions take the automatic bids; the rest go to the best results, measured by wins above bubble (a team's wins minus what a bubble team would have won against the same schedule). D2 bids are filled region by region. The label goes by the chance of getting in without winning the conference tournament: Lock 99%+, Near-Lock 90-99%, Solidly In 70-90%, On the Bubble 30-70%, Outside Looking In 10-30%, Must Win Conference Tournament under 10%. Tested as of December 23 on the past four seasons, all 99 Locks and Near-Locks made it, as did 124 of 147 teams labeled Solidly In. D3 conference tournaments use each conference's own field size, byes and host sites, and real results once they start; a few 2027 formats aren't confirmed yet, and the conference page says so. D1 and D2 brackets are generic for now, so their odds pause when conference tournaments begin."],
  ["Watch Score", "35% quality (a close game between good teams), 35% style, 30% stakes. Style is mostly how fast and high-scoring the game should be, from each team's Excitement style in its games so far and the predicted pace and score; a fifth is style contrast (the most extreme style stat in the game, and strength-vs-strength pairings). Stakes are (conference title odds for now; NCAA bids and seeds arrive with tournament mode)."],
  ["Excitement", "After the final, the Watch Score formula again with what actually happened: 35% quality, 35% style, 30% stakes. Quality swaps expected closeness for how much the result was really in doubt: the total movement of an in-game win probability (score, time left and the pregame spread), so a game that swings late scores high. It is still weighted toward two good teams. Stakes and team strength keep their pregame values. Style averages pace, the lower of the two teams' efficiencies, threes, dunks and transition points per 40 minutes. Doubt and style are percentiles against every 2025–26 game. Games between divisions have no Watch Score, so they get Style only."],
  ["Live scores", "On the day, scores and clocks come from ncaa.com about once a minute and run a minute or two behind. The live win probability is the same model Excitement uses: score, time left and the pregame spread. A game is flagged to switch to when 8 minutes or less are left (or it's in overtime) and the trailing team still has at least a 20% chance. Over the past two seasons, 60% of the games that rule flags finished within 5 points or in overtime, against 30% of all games."],
  ["Live Excitement", "From five minutes in, live games show where their Excitement rating is heading: the quality and style so far from the play-by-play, plus what usually still happens from this score with this much time left. On this season's games it was off by about 9 points five minutes in, 5 at halftime and 2.5 with five minutes to play. The overnight update sets the final rating."],
  ["Tuning", "Settings come from a time-ordered backtest: tuned on 2024–25, tested on 2025–26, every prediction using only earlier games. On the test season the model missed game margins by 9.3 points on average (last season's ratings carried forward: 10.6) and its D1 ratings on Selection Sunday matched the tournament composite's order at a 0.99 rank correlation."],
];

export default function Methodology() {
  return (
    <>
      <div className="sh"><div className="st">Methodology</div></div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill,minmax(300px,1fr))", gap: 12 }}>
        {STEPS.map(([t, b], i) => (
          <div key={t} className="panel">
            <div style={{ fontFamily: "'Bebas Neue',sans-serif", fontSize: 28, color: "var(--gold)", lineHeight: 1 }}>{i + 1}</div>
            <div style={{ fontWeight: 600, margin: "4px 0" }}>{t}</div>
            <div className="sd" style={{ fontSize: 12 }}>{b}</div>
          </div>
        ))}
      </div>
    </>
  );
}
