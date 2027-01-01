# Notes for Claude working on this repo

Northern Beaches Bus Watch, a public GitHub Pages site. `collector.py` runs from GitHub Actions
every few minutes and commits "update data" to `main`, so always fetch and rebase before pushing.

**Privacy (2 Jan 2027):** this repo and site are public and anonymous. Never put the owner's name, nickname,
GitHub handle, email, phone or address in code, comments, commit messages, PR titles or PR bodies; write "owner".
Commit as `Northern Beaches Bus Watch <nbbuswatch@users.noreply.github.com>` and push straight to a branch here;
don't open pull requests from a personal GitHub account, because the PR author shows publicly.

## Versioning (the owner asked for this to be handled automatically)

For every change you make that isn't routine data:

1. **Add an entry to `CHANGELOG.md`** at the top, under a heading with just a short title (`## <short title>`),
   then run `python tools/version.py`. It turns that into `## v1.NN (D Mon YYYY): <short title>` with the next
   number and today's Sydney date, and updates the version in the small line at the bottom of `index.html`
   (between `<!--ver-->` and `<!--/ver-->`). If you forget, the `version` workflow does it when CHANGELOG.md is
   pushed. Launch (26 Nov 2026) is v1.0; each release adds one to the second number (owner asked 29 Dec 2026).
   Several releases on one day each get their own number. Write it in plain English for a member of the public,
   not code detail. A new major version: write `## v2.0: <title>` and later ones carry on from 2.1.
2. **Counting changes.** If the change alters how any published figure is worked out (what counts as
   cancelled, on time, late, observed, scheduled, which routes or trips are included, and so on):
   - mark the changelog bullet **Counting change** and say from what date it applies
   - add a dated line to the "How this is measured" list in `index.html`, e.g.
     `<li><b>Changed 4 Dec 2026.</b> ...</li>`, so readers know numbers before and after aren't directly comparable
   - say whether past days were recalculated or only new days use the new method
3. **Version = the changelog heading.** `CHANGELOG.md` is the record of versions. Don't renumber old releases by hand;
   `tools/version.py` numbers them in order from the bottom. Tag pushes are blocked from Claude's cloud sessions,
   so don't tag.
4. **Skip all of this** for pure typo, wording or layout tweaks and small bug fixes that don't change any
   figure. Those go in the commit message only, though a batch of them can share one changelog line.

## One daily email (17 Dec 2026)

The owner asked for every Bus Watch update in ONE email a day, grouped by topic. Keep it that way: no job may
email on its own.
- **When:** 9am Sydney from the collect job (`tools/post_social.py auto` calls `tools/daily_email.py`), to
  nbbuswatch@gmail.com, subject "Bus Watch daily – ..." (the inbox tidy routine files it under Reports).
- **What:** Needs you, yesterday's report (`tools/daily_report.py` functions), group posts to paste (Mondays:
  last week's roundup), then whatever other jobs queued, grouped: Timetable changes, Weekly numbers, Run-time
  reports (with their files). Over 25 MB, the queued files follow in a "part 2" email.
- **The outbox:** other jobs call `mail_outbox.add()` (or `python tools/mail_outbox.py add --topic ...`). Items
  sit encrypted on the `mail-outbox` branch (key from TFNSW_API_KEY) until the 9am email sends and clears them.
  Without a token or key in a job, `add()` emails straight away so nothing is lost.
- **Test:** run the `daily-report` workflow. It sends a [Test] copy and leaves the outbox alone.
- **To undo:** in `timetable_monthly.email`, `weekly_digest.main` and `rt-report.yml`, use `mail_outbox.send_now`
  / `tools/study/send_report.py` again, and bring back the separate 9am group posts block and 6:13pm report
  block in `post_social.auto` (see git history before this change).
- `reports-archive` (run by hand) still emails at once, because the owner asks for it then.

## Prediction League is switched off (16 Dec 2026)

The owner asked for the Predictions tab to come off the site but for the code to be kept. Nothing was deleted:
`assets/tip.js`, the CSS in `index.html`, `worker/` (still deployed on Cloudflare, D1 data kept), `tools/tip_odds.py`
and the workflows are all still here. To bring it back:

1. In `index.html`, remove the three `<!-- PREDICTIONS OFF ... -->` comment wrappers (tab button, game section, tip.js script tag).
2. In `index.html`, set `const TIP_ON = true;` (just above `function showTab`).
3. In `.github/workflows/tips.yml`, uncomment the `schedule:` and `cron:` lines, then run it once by hand so `data/tip_odds.json` is fresh.
4. In `worker/wrangler.toml`, set `PAUSED = "0"` and put the cron back: `crons = ["*/10 * * * *"]`.
   Pushing that change redeploys the game server through `tips-server.yml` (it needs the two Cloudflare secrets).
5. Add a CHANGELOG line.

### What was stopped (17 Dec 2026, owner asked to stop all data collection used only by the game)

- `tips.yml`: the daily odds job (about 4:45am) no longer runs on a schedule. It still runs if started by hand.
- Game server (`worker/`): `PAUSED = "1"` makes it turn away new players, predictions and the daily points top-up
  (it answers 503 "paused"). Only `/health` and deleting your own account (`DELETE /me`) still work.
  Its 10-minute settling cron is set to `crons = []`, and `scheduled()` also does nothing while paused.
- `tips-server.yml` skips its live check (which joins a test player and places a test prediction) while paused.
- Nothing else on the site feeds the game. `tips-stats.yml` only reads counts when run by hand. The D1 database
  `nbbuswatch-tips-oc` and players' points are kept as they were.

## Monthly reports archive is built but hidden (16 Dec 2026)

The owner wants an archive of the monthly run-time route reports (full versions only: the summary plus each
route's detailed PDF), but not downloadable yet. This repo is public and GitHub Pages serves everything on `main`,
so the PDFs are kept **encrypted** on the `reports-archive` branch (same study key as `study-store`, see
`tools/study/store.sh`). Nothing is on `main` and nothing on the site links to it.

- **What runs:** `rt-report.yml` on the 1st of each month (started by `rt-record` after 2am Sydney, with a 7:15am schedule as backup) builds last month's reports, emails them, then
  files the full reports in the archive (`tools/study/archive.sh`, folder `YYYY-MM/` on `reports-archive`).
  Rerunning a month replaces that month. The first real month is December 2026, filed on 1 Jan 2027.
- **Check it:** run the `reports-archive` workflow with action `status` (months and counts only), or `email` with a
  month (`2026-12`) to get that month's full reports in the Bus Watch inbox.
- **The switch:** `tools/study/archive_public.txt`. It says `off`. While it's off, `publish` is refused and the
  monthly run publishes nothing.

**To make it public (only when the owner says yes):**
1. Change `tools/study/archive_public.txt` to `on` and push.
2. Run the `reports-archive` workflow with action `publish`. It decrypts every month to `reports/archive/` on `main`
   and builds `reports/archive/index.html` (`tools/study/archive_page.py`). Live at
   https://nbbuswatch.github.io/reports/archive/ after Pages updates. From then on each monthly run publishes itself.
3. Add a link from the site (for example in the About section or the footer of `index.html`), add a CHANGELOG
   entry, and add the page to `sitemap.xml` if he wants it found by search.
4. Before publishing, check the PDFs still follow his rules: grouped results only (no bus, driver or single run),
   never mention school run cancellations, legal notes box present.

**To hide it again:** set the switch back to `off`, then run `reports-archive` with action `unpublish`
(removes `reports/archive/` from `main`; the encrypted copies stay). Old copies stay in git history until the
monthly squash.

Note: the key comes from the `TFNSW_API_KEY` secret. If that secret is changed, the archive (and `study-store`)
can't be read any more, so re-encrypt first. Each month's emailed zip is a second copy.

## School holidays banner (17 Dec 2026)

The School tab shows a banner on student-free days, driven by `SCHOOL_HOLS` in `index.html` (search for it).
Dates are NSW public schools, Eastern division, from education.nsw.gov.au/schooling/calendars/<year>.
The list runs out after the spring 2027 holidays. When the Department publishes 2028 student term dates,
add summer 2027-28 (from Sat 18 Dec 2027, Term 4 2027 ends Fri 17 Dec) and the 2028 holidays.
Also add the new year's four terms to `SCHOOL_TERMS` just below it (the School tab's term dates section and countdown).
The Department's own 2027 page lists summer 2027-28 as from Tue 21 Dec 2027; check before adding. The banner
never mentions cancellations (owner's rule).

## Cancellation alerts (18 Dec 2026)

Riders turn on phone notifications for their saved buses (Next bus > My buses > "Cancellation alerts" card).
No Telegram (owner's choice for now) and no rider sign-up.

- **Site:** `assets/alerts.js` (the card, sign-up, sync of My buses), `sw.js` (`push` and `notificationclick`),
  `icons/badge-96.png`. The card stays hidden until `assets/alerts_api.json` exists.
- **Server:** `alerts/` is its own Cloudflare Worker, `nbbuswatch-alerts`, with its own D1 database `nbbuswatch-alerts`
  (separate from the paused game server in `worker/`). Deployed by `.github/workflows/alerts-server.yml` with the same
  two Cloudflare secrets; that workflow also writes `assets/alerts_api.json`.
- **How it sends:** a cron every 3 minutes reads `data/live.json` from the site. A saved bus with a set time matches a
  cancelled trip on the same route and direction within 10 minutes of that time, on its saved days (same match as
  My buses). Each phone gets each cancellation once (table `sent`). If a bus we warned about drops off the cancelled list
  for two data updates in a row (so a one-off blip doesn't count) and isn't due yet, the phone gets a "Back on" alert
  (owner asked 18 Dec). If it's cancelled again, they get "Cancelled again".
- Alerts tab (#alerts, owner asked 18 Dec) is one card (.alcard, owner OK'd "merge it"): #alertBuses (step 1, set-time buses only), #pushCard (step 2), #alertLog. Old note: (alertBusesView() in index.html: add/remove buses,
- Your stop (18 Dec 2026, owner asked): saved bus may carry stop (short stop name), off (minutes from first stop to it, from data/stops.json pats) and from (trip's first stop). time stays the trip START time, so matching (site and worker) is unchanged; display uses atStop(s, t) = start + off. abStops()/abOff() in index.html build the stop list and offsets (reuses NR.data / nearData()). Worker: cleanBuses keeps stop/off/from, prefers a cancelled trip with the same first stop, alerts while start + off is still ahead, messages say "at <stop>" and use the stop time.
- Alert taps (22 Dec 2026): push url is SITE/#alert=<route>|<dir>|<HH:MM start> (openUrl in the worker). showTab turns it into mb = {route, dir, time} on the mybus view and replaces the hash with #mybus; bare #alert opens Next bus. returnHome() ignores #alert so riders with saved buses aren't sent Home, and the 30-minute Home reset skips for 15 s after an alert tap. sw.js notificationclick rewrites older #next urls to #alert, posts {bwOpen: hash} to an open tab and focuses it, else opens a new window.
  time required, same nbbus.mybuses list as My buses) and #alertLog. sw.js keeps each alert it shows in Cache
  "nb-alerts-log" (./alerts-log.json, 7 days, 30 max) for the log. Owner wants cancelled in bold red, back on in bold green;
  notification titles start "🔴 CANCELLED" / "🔴 CANCELLED AGAIN" / "🟢 BACK ON" (push payload `kind`: cx/again/back/hello/test). Web push is hand-written with WebCrypto
  (RFC 8291 + VAPID); the key pair is made on first use and kept in the D1 `config` table. Don't delete that row or
  every rider has to turn alerts on again.
- **Stored per phone:** push address, its two keys, the bus list, dates. Nothing else. Turning off deletes the row;
  phones that stop working (404/410) are removed; sign-ups the site hasn't refreshed in 120 days are removed.
- **Check it:** `https://nbbuswatch-alerts.<subdomain>.workers.dev/health` shows the number of sign-ups and the last check.
- **Pause:** set `PAUSED = "1"` in `alerts/wrangler.toml` and push. Sign-ups still work, nothing is sent.
- Owner's rules apply to alert wording too: plain words, no school run cancellations, never a bus number or driver.
  The server also skips school-numbered routes (like 560n) and any trip marked school.
- The old Telegram bot code (`tools/telegram_bot.py`) is untouched and still off (no token).

## Private bus incident log (24 Dec 2026)

The owner asked to log traffic incidents (crashes, breakdowns) in the Region 8 area that involve or mention buses,
quietly, and review a month before anything is shown. Nothing is on the site, in posts or in emails, and no
CHANGELOG line yet (add one if it's ever published).

- **What runs:** `.github/workflows/incidents.yml` every 20 min (TfNSW Live Traffic incident and council-road
  incident feeds, open and closed) and once a day at 4:41am Sydney (also the last 3 days from the Historical Traffic
  API, `POST /v1/traffic/historicaldata`, which keeps a rolling 3 months). Backfilled from 28 Nov 2026.
- **What's kept:** incidents within 300 m of a Region 8 stop north of the Harbour, as `bus` (the incident names a bus),
  `affected` (only the advice mentions buses) or `context` (other crashes and breakdowns). TfNSW's text names no
  bus, driver or run, and none is added. Any public use must be grouped by suburb and month only.
- **Effect on Region 8 (owner asked 24 Dec):** each record gets a type, the Region 8 routes with a stop within 300 m,
  and `effect` = likely affected / no sign / can't tell / pending. It compares those routes' cancellations and late
  starts (over 5:59 at the first stop) from 30 min before to 90 min after the incident with the same clock window on
  other days of the same kind, from `data/history/trips`. A correlation, not proof; mid-route lateness isn't seen.
- **Where:** encrypted month files on the `incident-log` branch (key from `TFNSW_API_KEY`, as the mail outbox).
  Actions logs only print new/updated totals, because they're public.
- **Read it:** run the workflow by hand with action `export` and a base64 PEM public key; it leaves an encrypted
  copy on `tmp-incidents-export` (delete that branch after reading).

## Christmas look (24 Dec 2026)

The owner asked for a Christmas look "for the days of Christmas": 24, 25 and 26 Dec, Sydney time, every year.
- **Page:** the inline script just under the title in `index.html` (search `xmas`) adds `.xmas` to `<html>`,
  fairy lights, light falling snow over the whole page (fixed layer, pointer-events none, none with reduced motion), a greeting line and the Santa hat icon in the
  header and tab. Preview any day with `?xmas=1`, hide with `?xmas=0`. Data and the school holidays banner are untouched.
- **App icon:** the manifest can't change by date, so `.github/workflows/xmas.yml` runs just after midnight Sydney
  on 24-27 Dec and `tools/xmas/set_icons.py` copies `icons/xmas/` (24-26 Dec) or `icons/normal/` (other days) over
  `icons/icon-*.png` and `apple-touch-icon.png`. Run it by hand with `force` = `normal` if it ever sticks.
  Installed phone icons only change when the phone's browser next refreshes the web app, which can take a day or more.
- **Icon art:** `tools/xmas/make_icons.py icons/normal icons/xmas` (Pillow). If the normal icon is redrawn, copy the
  new files into `icons/normal/` and rerun it.
