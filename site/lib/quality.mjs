/** A combined score put on the shown scale, where 50 is a typical game: straight lines between the
 *  points of SCALE in pipeline/watch.py, which come with the nightly data (excitement/live.json). */
export function scaled(raw, scale) {
  if (!scale?.length) return raw;
  raw = Math.min(raw, scale.at(-1)[0]);
  const i = Math.max(1, scale.findIndex(([x]) => x >= raw));
  const [[x0, y0], [x1, y1]] = [scale[i - 1], scale[i]];
  return y0 + (raw - x0) * (y1 - y0) / (x1 - x0);
}

// A quarter of a game's closeness (or drama) counts whoever is playing; the rest scales with how
// good the teams are, q from 0 to 1. The same rule as quality() in pipeline/watch.py.
export const Q_FLOOR = 0.25;
export const discounted = (v, q) => v * (Q_FLOOR + (1 - Q_FLOOR) * q);
