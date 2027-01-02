// One game's play-by-play, boiled down to what live Excitement needs: GET /api/pbp?id=<ncaa game id>
//   {"el": seconds played, "period", "timeline": [[elapsed, home, away, period], ...], "poss",
//    "threes", "dunks", "trans", "home", "away"}, or {"el": 0} when there is none.
// Browsers ask for live games on screen, or for all of them when ranking what is on now. The CDN keeps each game's answer for 100 seconds,
// so each live game is read from ncaa.com's feed at most about once every two minutes.
import { readGame } from "../../lib/excite.mjs";

const API = "https://ncaa-api.henrygd.me/game";

export default async (req) => {
  const id = new URL(req.url).searchParams.get("id") || "";
  const send = (body, status, keep) => new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json",
      "Cache-Control": "public, max-age=0, must-revalidate",
      "Netlify-CDN-Cache-Control": `public, durable, s-maxage=${keep}`,
      "Netlify-Vary": "query=id",
    },
  });
  if (!/^\d{5,9}$/.test(id)) return send({ error: "bad id" }, 400, 3600);
  try {
    const r = await fetch(`${API}/${id}/play-by-play`, { signal: AbortSignal.timeout(7000) });
    if (r.status === 404) return send({ el: 0 }, 200, 100);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return send(readGame(await r.json()), 200, 100);
  } catch (e) {
    console.error(`${id}: ${e.message}`);
    return send({ error: "no play-by-play" }, 502, 30);
  }
};

export const config = { path: "/api/pbp" };
