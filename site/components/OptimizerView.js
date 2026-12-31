"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { odds, pct0 } from "@/lib/data";
import { START, gameOf, rules, slotsOf } from "@/lib/pool.mjs";

const SCORING = [["std", "1-2-4-8-16-32 (ESPN, CBS, NCAA)", [1, 2, 4, 8, 16, 32]], ["flat", "1-2-3-4-5-6", [1, 2, 3, 4, 5, 6]],
  ["fib", "2-3-5-8-13-21", [2, 3, 5, 8, 13, 21]], ["own", "Other", null]];
const SIZES = [5, 10, 25, 50, 100, 250, 1000];
const REACH = ["", "the Round of 32", "the Sweet 16", "the Elite Eight", "the Final Four", "the title game", "a championship"];
const fine = (x) => (x >= 0.0995 ? pct0(x) : x >= 0.0005 ? `${(100 * x).toFixed(1)}%` : "<0.1%");
const near = (l, m) => l.slug === m.slug && l.kind === m.kind;

/** Picks a bracket to win a pool: runs lib/pool.mjs in a worker so the page stays responsive. */
export default function OptimizerView({ d, color, regionName }) {
  const slots = useMemo(() => slotsOf(d), [d]);
  const name = (i) => slots[i].teams.map((t) => d.teams[t].name).join("/");
  const slug = (i) => d.teams[slots[i].teams[0]].slug;
  const bySlug = useMemo(() => Object.fromEntries(slots.map((_, i) => [d.teams[slots[i].teams[0]].slug, i])), [slots, d]);
  const [size, setSize] = useState("25");
  const [kind, setKind] = useState("std");
  const [own, setOwn] = useState(["1", "2", "4", "8", "16", "32"]);
  const [bonus, setBonus] = useState(false);
  const [locks, setLocks] = useState([]);                 // [{slug, kind: "must" | "cant", wins}]
  const [form, setForm] = useState({ slug: "", kind: "must", wins: 4 });
  const [r, setR] = useState(null), [busy, setBusy] = useState(null), [msg, setMsg] = useState(null);
  const worker = useRef(null), job = useRef(0), key = `cbb-pool-${d.season}`, ready = useRef(false);
  useEffect(() => {                                       // the last settings, kept in this browser
    try {
      const s = JSON.parse(localStorage.getItem(key) || "null");
      if (s) { setSize(s.size); setKind(s.kind); setOwn(s.own); setBonus(s.bonus); setLocks(s.locks.filter((l) => l.slug in bySlug)); }
    } catch (e) { /* storage unavailable or old settings */ }
    ready.current = true;
    return () => worker.current?.terminate();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const points = kind === "own" ? own.map(Number) : SCORING.find(([k]) => k === kind)[2];
  const n = Math.round(Number(size));
  const bad = !(n >= 2 && n <= 5000) ? "Enter a pool size from 2 to 5,000." : points.some((x) => !(x >= 0 && x <= 100 && Number.isInteger(x))) || !points.some(Boolean) ? "Points need to be whole numbers from 0 to 100." : null;
  const wanted = locks.map((l) => ({ slot: bySlug[l.slug], kind: l.kind, wins: l.wins }));
  const clash = rules(wanted).error;
  const trouble = bad || (clash ? (clash.length > 1 ? `${name(clash[0])} and ${name(clash[1])} can't both go that far. They'd meet first.` : `The overrides for ${name(clash[0])} contradict each other.`) : null);
  const sig = JSON.stringify([n, points, bonus, wanted]);

  const run = () => {
    if (trouble) return;
    try { localStorage.setItem(key, JSON.stringify({ size, kind, own, bonus, locks })); } catch (e) { /* storage unavailable */ }
    worker.current?.terminate();                          // a newer request replaces the one running
    const w = new Worker(new URL("../lib/pool.worker.mjs", import.meta.url), { type: "module" });
    worker.current = w;
    const id = ++job.current;
    setBusy(0); setMsg(null);
    w.onmessage = ({ data }) => {
      if (data.id !== id) return;
      if (data.progress != null) { setBusy(data.progress); return; }
      setBusy(null);
      w.terminate();
      if (data.result.error) setMsg("No bracket fits all of those overrides. Remove one and try again.");
      else setR({ ...data.result, sig });
    };
    w.onerror = () => { setBusy(null); setMsg("Something went wrong building the bracket. Reload the page and try again."); };
    w.postMessage({ id, d: { season: d.season, finished: d.finished, model: d.model, games: d.games, stages: [{ em: d.stages[0].em }], teams: d.teams.map((t) => ({ seed: t.seed })) },
      opts: { size: n, points, seedBonus: bonus, locks: wanted } });
  };
  // after the first bracket, a new override or setting updates it
  useEffect(() => {
    if (!r || r.sig === sig || trouble) return undefined;
    const t = setTimeout(run, 500);
    return () => clearTimeout(t);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sig, r, trouble]);

  const put = (l) => setLocks((old) => [...old.filter((x) => !near(x, l)), l]);
  /** Force a team through a game from the bracket, dropping overrides that stand in the way. */
  const force = (i, round) => setLocks((old) => {
    const me = old.find((l) => l.slug === slug(i) && l.kind === "must");
    if (me && me.wins === round + 1) return old.filter((l) => l !== me);
    const mine = new Set(Array.from({ length: round + 1 }, (_, q) => gameOf(i, q)));
    return [...old.filter((l) => l !== me && !(l.slug === slug(i) && l.wins <= round + 1)
      && !(l.kind === "must" && l.slug !== slug(i) && Array.from({ length: l.wins }, (_, q) => gameOf(bySlug[l.slug], q)).some((g) => mine.has(g)))),
    { slug: slug(i), kind: "must", wins: round + 1 }];
  });
  const sorted = slots.map((_, i) => i).sort((a, b) => name(a).localeCompare(name(b)));
  const input = (v, on, label, cls = "onum") => <input className={`tsearch ${cls}`} style={{ minWidth: 0 }} inputMode="numeric" aria-label={label} value={v} onChange={(e) => on(e.target.value.replace(/\D/g, ""))} />;
  return (
    <>
      <div className="sd" style={{ marginBottom: 12 }}>Finds the bracket most likely to win your pool. Beating a handful of friends mostly takes the favorites; beating hundreds takes a few good picks they won&apos;t have.{d.projected ? " This one uses the projected field, so treat it as a preview until the real bracket is out." : ""}</div>
      <div className="panel">
        <div className="oform">
          <div className="ofield"><span>People in the pool, counting you</span><span className="fbtns">
            {SIZES.map((s) => <button key={s} className={`fb ${n === s ? "on" : ""}`} aria-pressed={n === s} onClick={() => setSize(String(s))}>{s.toLocaleString()}</button>)}
            {input(size, setSize, "Pool size")}</span></div>
          <label>Points per round<select className="tsel" value={kind} onChange={(e) => setKind(e.target.value)}>{SCORING.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
          {kind === "own" ? <div className="ofield"><span>Points, first round to final</span><span className="opts">{own.map((x, i) => <span key={i}>{input(x, (y) => setOwn(own.map((o, j) => (j === i ? y : o))), `Points for round ${i + 1}`, "")}</span>)}</span></div> : null}
          <label className="ocheck"><input type="checkbox" checked={bonus} onChange={(e) => setBonus(e.target.checked)} />Add the winner&apos;s seed to each correct pick</label>
        </div>
        <div className="oform" style={{ marginTop: 14 }}>
          <div className="ofield"><span>Your own calls (optional)</span><span className="mpick">
            <select className="tsel" aria-label="Team" value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })}><option value="">Team…</option>{sorted.map((i) => <option key={i} value={slug(i)}>{name(i)} ({slots[i].seed})</option>)}</select>
            <select className="tsel" aria-label="Rule" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}><option value="must">has to reach</option><option value="cant">can&apos;t reach</option></select>
            <select className="tsel" aria-label="Round" value={form.wins} onChange={(e) => setForm({ ...form, wins: Number(e.target.value) })}>{REACH.map((l, k) => (k ? <option key={k} value={k}>{l}</option> : null))}</select>
            <button className="obtn sec" disabled={!form.slug} onClick={() => { put(form); setForm({ ...form, slug: "" }); }}>Add</button></span></div>
          <button className="obtn" onClick={run} disabled={!!trouble || busy != null}>{busy != null ? `Working… ${Math.round(100 * busy)}%` : r ? "Rebuild" : "Build my bracket"}</button>
        </div>
        {locks.length ? <ul className="olocks">{locks.map((l) => <li key={l.slug + l.kind}>{name(bySlug[l.slug])} {l.kind === "must" ? "has to reach" : "can't reach"} {REACH[l.wins]}<button aria-label="Remove" onClick={() => setLocks(locks.filter((x) => x !== l))}>×</button></li>)}</ul> : null}
        {trouble || msg ? <div className="psum" role="alert" style={{ color: "var(--orange)" }}>{trouble || msg}</div> : null}
      </div>
      {r ? <Result {...{ d, r, slots, name, color, regionName, force, locks, slug }} /> : null}
    </>
  );
}

function Result({ d, r, slots, name, color, regionName, force, locks, slug }) {
  const [copied, setCopied] = useState(false);
  const p = r.picks, fav = r.favorites.picks;
  const depth = (picks, i) => { let w = 0; while (w < 6 && picks[gameOf(i, w)] === i) w++; return w; };
  const bold = slots.map((_, i) => [i, depth(p, i), depth(fav, i)]).filter(([, a, b]) => a > b).sort((a, b) => b[1] - a[1] || r.reach[b[0]][b[1] - 1] - r.reach[a[0]][a[1] - 1]);
  const title = slots.map((_, i) => i).sort((a, b) => r.reach[b][5] - r.reach[a][5]).slice(0, 8);
  const T = (i) => `${slots[i].seed} ${name(i)}`;
  const text = () => [`Champion: ${T(p[62])}`, `Title game: ${T(p[60])} vs. ${T(p[61])}`, `Final Four: ${[56, 57, 58, 59].map((g) => T(p[g])).join(", ")}`,
    `Elite Eight: ${p.slice(48, 56).map(T).join(", ")}`, `Sweet 16: ${p.slice(32, 48).map(T).join(", ")}`, `Round of 32: ${p.slice(0, 32).map(T).join(", ")}`].join("\n");
  const g = r.graded;
  return (
    <>
      <div className="panel" style={{ margin: "14px 0" }}>
        <div className="ostats">
          <div><span className="lbl">Champion</span><b style={{ fontFamily: "inherit" }}>{T(p[62])}</b><span className="muted">over {T(p[60] === p[62] ? p[61] : p[60])}</span></div>
          <div><span className="lbl">Chance to win the pool</span><b>{fine(r.win)}</b><span className="muted">average entry {fine(1 / r.size)} · all favorites {fine(r.favorites.win)}</span></div>
          <div><span className="lbl">Expected points</span><b>{r.points.toFixed(0)}</b><span className="muted">all favorites {r.favorites.points.toFixed(0)}</span></div>
          {g ? <div><span className="lbl">How it did in {d.season}</span><b>{g.points}</b><span className="muted">points, {g.right} of 63 games, ahead of {pct0(g.beat)} of typical brackets</span></div> : null}
        </div>
        <div style={{ marginTop: 12 }}><button className="obtn sec" onClick={() => navigator.clipboard?.writeText(text()).then(() => { setCopied(true); setTimeout(() => setCopied(false), 2000); }).catch(() => {})}>{copied ? "Copied" : "Copy the picks"}</button></div>
      </div>
      <div className="mgrid">
        <div className="panel"><h3>Where it leaves the favorites</h3>
          {bold.length ? <ul className="mnotes">{bold.slice(0, 8).map(([i, w]) => <li key={i}><b>{T(i)}</b> to {REACH[w].replace("a championship", "win it all")}: {odds(r.reach[i][w - 1])} by our numbers, and about {odds(r.pub[i][w - 1])} of brackets should have it.</li>)}</ul>
            : <div className="psum">Nowhere. In a pool this size, the favorites are the best plan.</div>}</div>
        <div className="panel"><h3>Title picks</h3>
          <div className="tw" style={{ border: "none" }}><table><thead><tr><th className="tl">Team</th><th title="Chance of winning the title">Chance</th><th title="Our estimate of how many brackets pick this team to win">Picked by</th><th title="Chance divided by picks: above 1 means fewer people have this team than should">Value</th></tr></thead>
            <tbody>{title.map((i) => { const x = r.reach[i][5] / r.pub[i][5]; return <tr key={i}><td className="name">{T(i)}</td><td>{fine(r.reach[i][5])}</td><td>{fine(r.pub[i][5])}</td><td className={x > 1 ? "eff" : "muted"}>{x.toFixed(1)}</td></tr>; })}</tbody></table></div></div>
      </div>
      <div className="legend" style={{ marginBottom: 10 }}>Tap any team to send it through that game, and the rest of the bracket rebuilds around your call. Tap it again to undo. Percentages are the chance of getting that far.</div>
      {[0, 1, 2, 3].map((q) => { const reg = d.teams[slots[16 * q].teams[0]].region; return (
        <section key={q}><div className="h2"><i className="rdot" style={{ background: color(reg) }} />{regionName(reg)}</div>
          <div className="bwrap"><div className="bcols">{[0, 1, 2, 3].map((rd) => <Col key={rd} {...{ d, r, rd, from: START[rd] + q * (8 >> rd), n: 8 >> rd, slots, name, color, force, locks, slug }} />)}</div></div></section>); })}
      <section><div className="h2">Final Four</div><div className="bwrap"><div className="bcols">{[4, 5].map((rd) => <Col key={rd} {...{ d, r, rd, from: START[rd], n: 4 >> (rd - 3), slots, name, color, force, locks, slug }} />)}</div></div></section>
      <details className="tmeth"><summary>How the optimizer works</summary><div className="sd">
        <p>We play the tournament {r.sims.toLocaleString()} times from our ratings, fill in thousands of brackets the way the public usually picks, and search for the bracket that finishes first most often. The chance to win comes from another {r.sims.toLocaleString()} tournaments the search never saw.</p>
        <p>The public&apos;s picks are our estimate, not a live count. It leans on seeds and ratings the way real brackets did in 2026, when ncaa.com published how many people picked each contender. Hometown and big-name favorites in your own pool will differ, so if everyone you know is taking one team, add a call against it.</p>
        <p>The chance to win assumes our ratings are right about every team, so read it as a way to compare brackets, not a promise. Several brackets can be nearly as good as this one. Ties split the win.</p>
      </div></details>
    </>
  );
}

function Col({ d, r, rd, from, n, slots, name, color, force, locks, slug }) {
  const rounds = d.rounds.slice(-6);
  return (
    <div className="bcol"><div className="lbl">{rounds[rd].name}</div><div className="bstack">{Array.from({ length: n }, (_, k) => {
      const g = from + k, two = rd ? [0, 1].map((h) => r.picks[START[rd - 1] + 2 * (g - START[rd]) + h]) : [2 * g, 2 * g + 1];
      return <div key={g} className="bg">{two.map((i) => {
        const on = r.picks[g] === i, held = locks.some((l) => l.kind === "must" && l.slug === slug(i) && l.wins > rd);
        return <button key={i} className={`opick ${on ? "on" : ""}`} aria-pressed={on} title={`${name(i)}: ${odds(r.reach[i][rd])} to get through this round, picked by about ${odds(r.pub[i][rd])}`} onClick={() => force(i, rd)}>
          <span><span className="tseed" style={{ borderColor: color(d.teams[slots[i].teams[0]].region) }}>{slots[i].seed}</span><span className="nm">{name(i)}</span>{held ? <span className="lk">yours</span> : null}</span><b>{odds(r.reach[i][rd])}</b></button>;
      })}</div>;
    })}</div></div>
  );
}
