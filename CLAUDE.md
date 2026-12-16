# Notes for Claude working on this repo

Northern Beaches Bus Watch, a public GitHub Pages site. `collector.py` runs from GitHub Actions
every few minutes and commits "update data" to `main`, so always fetch and rebase before pushing.

## Versioning (the owner asked for this to be handled automatically)

For every change you make that isn't routine data:

1. **Add an entry to `CHANGELOG.md`** at the top, under a heading `## vYYYY.MM.DD: <short title>`
   (Sydney date). If there's already an entry for today, add to it. Write it in plain English for a
   member of the public, not code detail.
2. **Counting changes.** If the change alters how any published figure is worked out (what counts as
   cancelled, on time, late, observed, scheduled, which routes or trips are included, and so on):
   - mark the changelog bullet **Counting change** and say from what date it applies
   - add a dated line to the "How this is measured" list in `index.html`, e.g.
     `<li><b>Changed 4 Dec 2026.</b> ...</li>`, so readers know numbers before and after aren't directly comparable
   - say whether past days were recalculated or only new days use the new method
3. **Version = the changelog heading.** `CHANGELOG.md` is the record of versions (add `-2`, `-3` if there's
   already an entry that day and it's a separate release). Optionally also tag the commit `vYYYY.MM.DD`, but
   tag pushes are blocked from Claude's cloud sessions, so don't fail or retry if that's refused.
4. **Skip all of this** for pure typo, wording or layout tweaks and small bug fixes that don't change any
   figure. Those go in the commit message only, though a batch of them can share one changelog line.

## Prediction League is switched off (16 Dec 2026)

The owner asked for the Predictions tab to come off the site but for the code to be kept. Nothing was deleted:
`assets/tip.js`, the CSS in `index.html`, `worker/` (still deployed on Cloudflare, D1 data kept), `tools/tip_odds.py`
and the workflows are all still here. To bring it back:

1. In `index.html`, remove the three `<!-- PREDICTIONS OFF ... -->` comment wrappers (tab button, game section, tip.js script tag).
2. In `index.html`, set `const TIP_ON = true;` (just above `function showTab`).
3. In `.github/workflows/tips.yml`, uncomment the `schedule:` and `cron:` lines, then run it once by hand so `data/tip_odds.json` is fresh.
4. Add a CHANGELOG line.
