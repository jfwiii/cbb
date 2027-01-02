# Working on this repo

DESIGN.md holds the decisions, operations notes and work list. Read its status section first.

## Keep the Methodology page in sync (owner's rule)

`site/app/methodology/page.js` has to match what the site does. For any change to ratings, predictions, odds, scores, stats,
data sources or tournament features, in the same push:

1. Run `python -m tools.methodology`. It compares the page's numbers with the code and lists entries whose code changed.
2. Reread each listed entry against the change. Fix anything wrong, missing or out of date, including the same wording in
   `pipeline/glossary.py` and the site's hover text.
3. Record it: `python -m tools.methodology reviewed "Entry title"`. Never record an entry you haven't reread.
4. New features: add an entry, list its code in `SOURCES`, and add its key numbers to `facts()`, all in `tools/methodology.py`.
5. Tell the owner which entries changed.

Writing the page: one plain sentence first, then details. No jargon. Avoid numbers that drift during the season; say it
generally instead ("roughly 2 to 3 points").

## Before pushing

Run `python -m pytest -q tests`, `node --test tests/*.test.mjs` and `cd site && npm run build`. Pushes to `main` that touch
`site/` deploy, and each deploy costs credits, so group them.
