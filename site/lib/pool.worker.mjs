import { graded, optimize } from "./pool.mjs";

self.onmessage = ({ data: { id, d, opts } }) => {
  const r = optimize(d, { ...opts, onProgress: (p) => self.postMessage({ id, progress: p }) });
  if (r.picks) r.graded = graded(d, r.picks, opts.points, opts.seedBonus);
  self.postMessage({ id, result: r });
};
