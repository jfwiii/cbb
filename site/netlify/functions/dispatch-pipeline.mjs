// Netlify scheduled function: starts the nightly data pipeline on GitHub Actions.
//
// GitHub's own cron fired hours late or not at all, so Netlify keeps the schedule instead
// (DESIGN.md, "Operations"); the workflow has no cron of its own.
//
// Needs GITHUB_DISPATCH_TOKEN: a fine-grained token limited to jfwiii/cbb with
// "Actions: Read and write". Set it in Netlify (Site configuration > Environment variables).

const REPO = "jfwiii/cbb";
const WORKFLOW = "pipeline.yml";

export default async () => {
  // Off-season (May-October): Monday mornings only, for roster and schedule updates.
  const now = new Date();
  const month = now.getUTCMonth() + 1;
  if (month >= 5 && month <= 10 && !(now.getUTCDay() === 1 && now.getUTCHours() < 12)) {
    console.log("off-season: weekly runs only (Monday morning); skipped");
    return new Response("skipped (off-season)", { status: 200 });
  }
  const token = process.env.GITHUB_DISPATCH_TOKEN;
  if (!token) {
    console.error("GITHUB_DISPATCH_TOKEN is not set; pipeline not started");
    return new Response("missing token", { status: 500 });
  }
  const res = await fetch(
    `https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "cbb-netlify-scheduler",
      },
      body: JSON.stringify({ ref: "main", inputs: { mode: "nightly" } }),
    },
  );
  const text = await res.text();
  if (res.status !== 204) {
    console.error(`dispatch failed: HTTP ${res.status} ${text}`);
    return new Response(`dispatch failed: ${res.status}`, { status: 502 });
  }
  console.log(`pipeline dispatched at ${new Date().toISOString()}`);
  return new Response("dispatched", { status: 200 });
};

// 09:19 and 15:19 UTC = 4:19 / 10:19 a.m. ET in standard time (5:19 / 11:19 during DST).
export const config = { schedule: "19 9,15 * * *" };
