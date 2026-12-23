"use client";
import { useEffect, useRef, useState } from "react";
import { fmtDate, signed } from "@/lib/data";
// Small SVG charts shared by team and player pages (same look as the usage chart).

const AX = { fill: "var(--t3)", fontSize: 12, fontFamily: "DM Mono" };

function ticks(lo, hi, step) {
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(v);
  return out;
}

/** Scatter of points {key, x, y, label?, tone?: "hi" | "mid" | undefined, tip?}.
 *  Highlighted points ("hi") are drawn last and labelled; "mid" points are emphasised and
 *  labelled only when `labelMid`. Dashed lines mark `refX` / `refY` (e.g. division averages). */
export function ScatterChart({ points, xLabel, yLabel, xStep = 10, yStep = 10, xFmt = (v) => v,
  yFmt = (v) => v, refX, refY, height = 320, labelMid = false, pad = 2 }) {
  const pts = points.filter((p) => p.x != null && p.y != null);
  if (pts.length < 3) return null;
  const W = 1000, H = height, L = 50, R = 18, T = 18, B = 36;
  const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
  const x0 = Math.min(...xs) - pad, x1 = Math.max(...xs) + pad;
  const y0 = Math.min(...ys) - pad, y1 = Math.max(...ys) + pad;
  const X = (v) => L + ((v - x0) / (x1 - x0)) * (W - L - R);
  const Y = (v) => H - B - ((v - y0) / (y1 - y0)) * (H - T - B);
  const order = [...pts].sort((a, b) => (a.tone === "hi") - (b.tone === "hi") || (a.tone === "mid") - (b.tone === "mid"));
  const labels = pts.filter((p) => p.label && (p.tone === "hi" || (labelMid && p.tone === "mid")));
  // Greedy label placement: highlighted point first, then the rest; each label takes the
  // candidate spot around its dot that overlaps least with labels and emphasised dots.
  const placed = [];
  const dots = labels.map((p) => ({ x: X(p.x), y: Y(p.y), r: p.tone === "hi" ? 7 : 5 }));
  const hit = (a, b) => !(a.x2 < b.x1 || b.x2 < a.x1 || a.y2 < b.y1 || b.y2 < a.y1);
  const spot = (p) => {
    const cx = X(p.x), cy = Y(p.y), w = p.label.length * 7.1, g = 9;
    const cands = [[cx + g, cy + 4, "start"], [cx - g, cy + 4, "end"], [cx, cy - g - 2, "middle"],
      [cx, cy + g + 12, "middle"], [cx + g, cy - g, "start"], [cx - g, cy - g, "end"],
      [cx + g, cy + g + 8, "start"], [cx - g, cy + g + 8, "end"],
      [cx + g, cy - 2 * g - 4, "start"], [cx - g, cy - 2 * g - 4, "end"],
      [cx + g, cy + 2 * g + 12, "start"], [cx - g, cy + 2 * g + 12, "end"],
      [cx, cy - 2 * g - 12, "middle"], [cx, cy + 2 * g + 22, "middle"]];
    let best = null;
    cands.forEach(([x, y, anchor], k) => {
      const x1 = anchor === "start" ? x : anchor === "end" ? x - w : x - w / 2;
      const r = { x1, x2: x1 + w, y1: y - 11, y2: y + 3 };
      let cost = k * 0.01;
      if (r.x1 < L || r.x2 > W - R || r.y1 < T || r.y2 > H - B) cost += 50;
      placed.forEach((q) => { if (hit(r, q)) cost += 100; });
      dots.forEach((d) => { if (hit(r, { x1: d.x - d.r, x2: d.x + d.r, y1: d.y - d.r, y2: d.y + d.r })) cost += 8; });
      if (!best || cost < best.cost) best = { cost, x, y, anchor, r };
    });
    if (best.cost >= 100 && p.tone !== "hi") return null;   // no clean spot: hover still works
    placed.push(best.r);
    return { x: best.x, y: best.y, anchor: best.anchor, dx: 0 };
  };
  labels.sort((a, b) => (b.tone === "hi") - (a.tone === "hi"));
  return (
    <svg width="100%" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${yLabel} against ${xLabel}`}>
      {ticks(y0, y1, yStep).map((v) => (
        <g key={"y" + v}>
          <line x1={L} x2={W - R} y1={Y(v)} y2={Y(v)} stroke="#22324a" />
          <text x={L - 8} y={Y(v) + 4} textAnchor="end" {...AX}>{yFmt(v)}</text>
        </g>
      ))}
      {ticks(x0, x1, xStep).map((v) => <text key={"x" + v} x={X(v)} y={H - B + 18} textAnchor="middle" {...AX}>{xFmt(v)}</text>)}
      <text x={W - R} y={H - 4} textAnchor="end" {...AX}>{xLabel} →</text>
      <text x={L} y={T - 5} {...AX}>{yLabel} ↑</text>
      {refX != null ? <line x1={X(refX)} x2={X(refX)} y1={T} y2={H - B} stroke="var(--t3)" strokeDasharray="5 5" /> : null}
      {refY != null ? <line x1={L} x2={W - R} y1={Y(refY)} y2={Y(refY)} stroke="var(--t3)" strokeDasharray="5 5" /> : null}
      {order.map((p) => (
        <circle key={p.key} cx={X(p.x)} cy={Y(p.y)} r={p.tone === "hi" ? 7 : p.tone === "mid" ? 5 : 3.5}
          fill={p.tone === "hi" ? "var(--gold)" : p.tone === "mid" ? "var(--blue)" : "var(--t3)"}
          fillOpacity={p.tone ? 0.85 : 0.35} stroke={p.tone === "hi" ? "var(--t1)" : "none"}>
          <title>{p.tip || p.label}</title>
        </circle>
      ))}
      {labels.map((p) => {
        const s = spot(p);
        if (!s) return null;
        return <text key={"l" + p.key} x={s.x + s.dx} y={s.y} textAnchor={s.anchor} fontSize="13"
          fontFamily="Outfit" fill={p.tone === "hi" ? "var(--gold)" : "var(--t1)"}>{p.label}</text>;
      })}
    </svg>
  );
}

/** Rating over time, drawn at the panel's real width. `trend` is [[date, margin, rank], ...]. */
export function TrendChart({ trend, height = 280 }) {
  const box = useRef(null);
  const [W, setW] = useState(600);
  const [hover, setHover] = useState(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(([e]) => setW(Math.max(240, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const pts = (trend || []).filter((x) => x[1] != null).map(([date, em, rk]) => ({ date, em, rk, t: Date.parse(date) }));
  if (pts.length < 2) return <div className="muted">Not enough ratings yet for a trend.</div>;
  const H = height, L = 40, R = 16, T = 14, B = 26;
  const lo = Math.min(...pts.map((p) => p.em)), hi = Math.max(...pts.map((p) => p.em));
  const step = [1, 2, 5, 10, 20].find((v) => (hi - lo) / v <= 5) || 20;
  const y0 = Math.floor(lo / step) * step, y1 = Math.max(Math.ceil(hi / step) * step, y0 + step);
  const t0 = pts[0].t, t1 = pts[pts.length - 1].t;
  const X = (t) => L + ((t - t0) / (t1 - t0 || 1)) * (W - L - R);
  const Y = (v) => H - B - ((v - y0) / (y1 - y0)) * (H - T - B);
  const n = Math.min(pts.length, W < 420 ? 3 : 5);
  const xt = [...new Set(Array.from({ length: n }, (_, i) => Math.round((i * (pts.length - 1)) / (n - 1))))].map((i) => pts[i]);
  const move = (e) => {
    const x = e.clientX - e.currentTarget.getBoundingClientRect().left;
    setHover(pts.reduce((a, p) => (Math.abs(X(p.t) - x) < Math.abs(X(a.t) - x) ? p : a)));
  };
  const cur = hover || pts[pts.length - 1];
  return (
    <div ref={box}>
      <div className="lbl" style={{ marginBottom: 4 }}>{fmtDate(cur.date, { month: "short", day: "numeric" })} · Margin {signed(cur.em)}{cur.rk ? ` · #${cur.rk}` : ""}</div>
      <svg width={W} height={H} style={{ display: "block", maxWidth: "100%", touchAction: "pan-y" }} role="img"
        aria-label={`Margin from ${signed(pts[0].em)} on ${pts[0].date} to ${signed(pts[pts.length - 1].em)} on ${pts[pts.length - 1].date}`}
        onPointerMove={move} onPointerDown={move} onPointerLeave={() => setHover(null)}>
        {ticks(y0, y1, step).map((v) => (
          <g key={v}>
            <line x1={L} x2={W - R} y1={Y(v)} y2={Y(v)} stroke="#22324a" />
            <text x={L - 8} y={Y(v) + 4} textAnchor="end" {...AX} fontSize={11}>{v > 0 ? `+${v}` : v}</text>
          </g>
        ))}
        {xt.map((p, i) => <text key={p.date} x={X(p.t)} y={H - 6} textAnchor={i === 0 ? "start" : i === xt.length - 1 ? "end" : "middle"} {...AX} fontSize={11}>{fmtDate(p.date, { month: "short", day: "numeric" })}</text>)}
        {hover ? <line x1={X(cur.t)} x2={X(cur.t)} y1={T} y2={H - B} stroke="var(--t3)" /> : null}
        <polyline points={pts.map((p) => `${X(p.t)},${Y(p.em)}`).join(" ")} fill="none" stroke="var(--gold)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={X(cur.t)} cy={Y(cur.em)} r="4.5" fill="var(--gold)" stroke="var(--panel)" strokeWidth="2" />
      </svg>
    </div>
  );
}

/** Chance of each final win total. The 80% range is solid, the tails faded. */
export function WinsChart({ dist, games, lo, hi }) {
  const box = useRef(null);
  const [W, setW] = useState(600);
  const [hover, setHover] = useState(null);
  useEffect(() => {
    const el = box.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(([e]) => setW(Math.max(240, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  if (!dist?.length) return null;
  const H = 170, T = 20, B = 26, slot = Math.min(W / dist.length, 64), L = (W - slot * dist.length) / 2;
  const max = Math.max(...dist.map((d) => d[1]));
  const h = (p) => Math.max(1.5, (p / max) * (H - T - B));
  const bw = Math.max(4, Math.min(slot - 2, 44)), every = Math.ceil(46 / slot);
  const modal = dist.reduce((a, d) => (d[1] > a[1] ? d : a))[0];
  const cur = dist.find((d) => d[0] === hover);
  const atLeast = cur ? dist.filter((d) => d[0] >= cur[0]).reduce((s, d) => s + d[1], 0) : null;
  const pc = (v) => (v < 0.01 ? "<1%" : `${Math.round(100 * v)}%`);
  return (
    <div ref={box}>
      <div className="lbl">{cur ? `${cur[0]}-${games - cur[0]}: ${pc(cur[1])} · at least ${cur[0]} wins: ${pc(Math.min(1, atLeast))}` : "Chance of each final record · solid = 80% range"}</div>
      <svg width={W} height={H} style={{ display: "block", maxWidth: "100%" }} role="img" aria-label={`Most likely final record ${modal}-${games - modal}`} onPointerLeave={() => setHover(null)}>
        <line x1={L} x2={W - L} y1={H - B} y2={H - B} stroke="#22324a" />
        {dist.map(([w, p], i) => {
          const x = L + i * slot, y = H - B - h(p), r = Math.min(4, bw / 2, h(p));
          const x0 = x + (slot - bw) / 2;
          return (
            <g key={w} onPointerEnter={() => setHover(w)} onPointerDown={() => setHover(w)}>
              <rect x={x} y={0} width={slot} height={H} fill="transparent" />
              <path d={`M${x0},${H - B}V${y + r}Q${x0},${y} ${x0 + r},${y}H${x0 + bw - r}Q${x0 + bw},${y} ${x0 + bw},${y + r}V${H - B}Z`}
                fill="var(--gold)" fillOpacity={hover === w ? 1 : w >= lo && w <= hi ? 0.8 : 0.3} />
              {w === modal || (slot >= 40 && w >= lo && w <= hi) ? <text x={x + slot / 2} y={y - 5} textAnchor="middle" {...AX} fontSize={11}>{pc(p)}</text> : null}
              {(w - modal) % every === 0 ? <text x={x + slot / 2} y={H - 8} textAnchor="middle" {...AX} fontSize={11}>{w}-{games - w}</text> : null}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

const ZONE_COLORS = { rim: "var(--orange)", mid: "var(--t3)", three: "var(--blue)" };

/** One stacked bar per player: share of shots at the rim, on 2-pt jumpers and from three,
 *  with FG% printed in segments wide enough to hold it. */
/** Round shares to whole percents that add to exactly 100 (largest remainder). */
function round100(vals) {
  const tot = vals.reduce((a, v) => a + v, 0);
  if (!tot) return vals.map(() => 0);
  const raw = vals.map((v) => (100 * v) / tot), out = raw.map(Math.floor);
  let left = 100 - out.reduce((a, v) => a + v, 0);
  raw.map((v, i) => [v - Math.floor(v), i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (left > 0) { out[i] += 1; left -= 1; } });
  return out;
}

export function ShotDiet({ players }) {
  const rows = players.map((p) => {
    const z = { rim: [p.rim_m || 0, p.rim_a || 0], mid: [p.jumper_m || 0, p.jumper_a || 0],
                three: [p.three_m || 0, p.three_a || 0] };
    const n = z.rim[1] + z.mid[1] + z.three[1];
    return { name: p.name, z, n };
  }).filter((r) => r.n >= 10).sort((a, b) => b.n - a.n);
  if (!rows.length) return null;
  return (
    <div className="panel" style={{ marginBottom: 14 }}>
      <h3>Shot diet <span className="lbl">share of each player's shots by zone, then FG% there · players with 10+ shots</span></h3>
      <div className="diet">
        {rows.map((r) => (
          <div key={r.name} className="diet-row">
            <span className="diet-name">{r.name}</span>
            <span className="diet-bar">
              {(() => {
                const keys = ["rim", "mid", "three"];
                const share = round100(keys.map((k) => r.z[k][1]));
                return keys.map((k, i) => {
                  const [m, a] = r.z[k];
                  if (!a) return null;
                  const w = (100 * a) / r.n, fg = Math.round((100 * m) / a);
                  return (
                    <span key={k} className="diet-seg" style={{ width: `${w}%`, background: ZONE_COLORS[k] }}
                      title={`${k === "rim" ? "At the rim" : k === "mid" ? "2-pt jumpers" : "3-pointers"}: ${share[i]}% of shots, ${m}-${a} (${fg}% FG)`}>
                      {w >= 24 ? <><b>{share[i]}%</b>&nbsp;· {fg}% FG</> : w >= 9 ? <b>{share[i]}%</b> : ""}
                    </span>
                  );
                });
              })()}
            </span>
            <span className="diet-n">{r.n} FGA</span>
          </div>
        ))}
      </div>
      <div className="legend">
        <span style={{ color: ZONE_COLORS.rim }}>■</span> at the rim · <span style={{ color: ZONE_COLORS.mid }}>■</span> 2-pt jumpers · <span style={{ color: ZONE_COLORS.three }}>■</span> 3-pointers. From play-by-play games.
      </div>
    </div>
  );
}
