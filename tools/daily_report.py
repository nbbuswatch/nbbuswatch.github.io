"""Checks and figures for Bus Watch's daily email report (moved off Claude onto GitHub, 11 Dec 2026).

17 Dec 2026: the report no longer goes out on its own at 6:13pm. tools/daily_email.py uses these functions in the
one 9am email (yesterday's figures). Run by hand, this file still prints or sends the old evening-style report:
post health, site/data health, today's numbers, automatic consistency checks, new inbox mail (sender + subject
only, read-only) and today's posts ready to paste (text + images).
  python tools/daily_report.py          -> print the report, no email
  python tools/daily_report.py --email  -> email it (always to the Bus Watch inbox, nbbuswatch@gmail.com)
  python tools/daily_report.py --email --test  -> same, subject starts "[Test]"
"""
import csv
import datetime as dt
import html
import json
import os
import re
import subprocess
import sys

try:
    from zoneinfo import ZoneInfo
    SYD = ZoneInfo("Australia/Sydney")
except Exception:  # pragma: no cover
    SYD = dt.timezone(dt.timedelta(hours=11))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SOC = os.path.join(DATA, "social")
COPIES = os.path.join(SOC, "copies")
SKIP_SUBJECTS = ("Daily group posts", "Bus Watch daily", "Bus Watch weekly numbers", "Bus Watch post copy",
                 "OK to post?", "Bus Watch check")
# 11 Dec 2026: the sending Gmail (GMAIL_USER secret) isn't the Bus Watch account, so mail used to go to that
# account's own inbox and never reached Bus Watch. Always send to the Bus Watch inbox (REPORT_TO overrides).
BUS_WATCH_INBOX = os.environ.get("REPORT_TO") or "nbbuswatch@gmail.com"
PHISH = re.compile(r"violat|suspend|disabled|verify your|appeal|copyright|restricted|unusual activity", re.I)


def n(v):
    try:
        return int(float(v or 0))
    except ValueError:
        return 0


def one_in(c, s):
    return f"1 in {round(s / c)}" if c else "none"


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def rows(path):
    with open(os.path.join(DATA, path), newline="") as fh:
        return list(csv.DictReader(fh))


def post_health(now):
    st = load(os.path.join(SOC, "posted.json"), {})
    fb, ig = st.get("facebook", {}), st.get("instagram", {})
    today = now.date().isoformat()
    items, bad = [], []
    tok = fb.get("token", {})
    if tok.get("state") == "dead":
        bad.append("🔴 Facebook token dead: replace FB_PAGE_TOKEN in GitHub secrets")
    want = ["story", "summary"] + (["weekly"] if now.weekday() == 0 else []) + (["timelapse"] if now.weekday() == 5 else [])
    names = {"story": "6:45am story", "summary": "daily Reel", "weekly": "weekly", "timelapse": "Saturday 10am post"}
    due_at = {"story": (6, 45), "summary": (18, 0) if now.weekday() == 6 else (17, 30), "weekly": (9, 0), "timelapse": (10, 0)}
    for k in want:
        if fb.get(k) != today and (now.hour, now.minute) < due_at[k]:
            items.append(f"{names[k]} not due yet")
            continue
        if fb.get(k) == today:
            igr = ig.get(k, "")
            ok_ig = igr.startswith(today) and " ok" in igr
            items.append(f"{names[k]} ✅" + ("" if ok_ig else " (Instagram: " + (igr[17:80] or "no record") + ")"))
            if not ok_ig:
                bad.append(f"⚠️ {names[k]} went up on Facebook but Instagram didn't confirm: {igr[17:120] or 'no record'}")
        else:
            tries = fb.get(f"{k}_tries", {}).get(today, 0)
            items.append(f"{names[k]} ❌")
            err = fb.get("last_error", "")
            bad.append(f"🔴 {names[k]} didn't go up today ({tries} tries)" + (f". Last error: {err[17:170]}" if err.startswith(today) else ""))
    if now.weekday() not in (0, 2, 4):   # group posts are Mon, Wed, Fri only (25 Dec 2026)
        pass
    elif fb.get("groups") == today:
        items.append("group posts emailed ✅")
    else:
        bad.append("⚠️ 9am group posts weren't emailed today")
    d = fb.get("doubles", {})
    if d.get("date") == today and d.get("issues"):
        bad.append("⚠️ Possible double post: " + "; ".join(map(str, d["issues"]))[:200])
    return "Posts: " + " · ".join(items), bad


def site_health(now):
    bad = []
    live = load(os.path.join(DATA, "live.json"), {})
    try:
        age = (now - dt.datetime.fromisoformat(live["updated"])).total_seconds() / 60
    except Exception:
        age = 9999
    if age > 30 or live.get("status") != "ok":
        bad.append(f"🔴 Live data stale or not ok (updated {live.get('updated', '?')}, status {live.get('status', '?')})")
    try:
        last = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%cI"], capture_output=True, text=True).stdout.strip()
        cage = (now - dt.datetime.fromisoformat(last)).total_seconds() / 60
        if cage > 20:
            bad.append(f"⚠️ Last data commit was {cage:.0f} min ago")
    except Exception:
        pass
    return ("🌐 Site: data fresh" if not bad else "🌐 Site: problem"), bad


def numbers(now, day=None, label="Today"):
    today = (day or now.date()).isoformat()
    daily = {r["date"]: r for r in rows("history/r8_daily.csv")}
    t = daily.get(today, {})
    s, c, o, on = n(t.get("scheduled")), n(t.get("cancelled")), n(t.get("observed")), n(t.get("ontime"))
    wk = [((day or now.date()) - dt.timedelta(days=i)).isoformat() for i in range(7)]
    ws = sum(n(daily[d]["scheduled"]) for d in wk if d in daily)
    wc = sum(n(daily[d]["cancelled"]) for d in wk if d in daily)
    line = (f"📊 {label}: {c:,} of {s:,} cancelled ({one_in(c, s)})" + (f", {100 * on / o:.0f}% on time" if o and o >= 0.9 * max(1, s - c) else ", on time left blank (not all buses tracked)" if o else "")
            + f" · 7 days: {wc:,} cancelled ({one_in(wc, ws)})")
    return line


def record(now, day=None, word="today"):
    """Alert line if the day's cancellations beat every earlier day since tracking began (27 Nov), the same test
    that turns on the record face in the Reel. '' otherwise."""
    today = (day or now.date()).isoformat()
    daily = {r["date"]: r for r in rows("history/r8_daily.csv")}
    if today not in daily:
        return ""
    c = n(daily[today]["cancelled"])
    prev = [(n(r["cancelled"]), d) for d, r in daily.items() if "2026-11-27" <= d < today and n(r["scheduled"])]
    if len(prev) < 7 or c <= max(prev)[0]:
        return ""
    pc, pd = max(prev)
    when = dt.date.fromisoformat(pd).strftime("%a %-d %b")
    return f"🔥 NEW RECORD: {c:,} trips cancelled {word}, the most since tracking began (previous worst {pc:,} on {when})"


def checks(now):
    """Automatic consistency checks: the same numbers must agree everywhere."""
    bad = []
    today = now.date()
    days = {(today - dt.timedelta(days=i)).isoformat() for i in range(2)}
    daily = {r["date"]: r for r in rows("history/r8_daily.csv")}
    per = {}
    for r in rows("history/r8_routes_daily.csv"):
        if r["date"] in days:
            a = per.setdefault(r["date"], [0, 0])
            a[0] += n(r["scheduled"]); a[1] += n(r["cancelled"])
            if n(r["cancelled"]) > n(r["scheduled"]):
                bad.append(f"⚠️ Route {r['route']} on {r['date']}: more cancelled than due")
    for d, (s, c) in per.items():
        if d in daily and n(daily[d]["cancelled"]) != c:
            bad.append(f"⚠️ {d}: network says {daily[d]['cancelled']} cancelled, routes add to {c}")
    summ = load(os.path.join(DATA, "summary.json"), {})
    sd = {x["date"]: x for x in summ.get("daily", [])}
    for d in days:
        if d in sd and d in daily and sd[d]["cancelled"] != n(daily[d]["cancelled"]):
            bad.append(f"⚠️ {d}: site summary {sd[d]['cancelled']} vs history {daily[d]['cancelled']} cancelled")
    return bad


REPO = "nbbuswatch/nbbuswatch.github.io"
OK_AUTHORS = {"actions@users.noreply.github.com", "nbbuswatch@users.noreply.github.com", "noreply@anthropic.com",
              "41898282+github-actions[bot]@users.noreply.github.com"}
# the owner's own GitHub login(s), comma separated, from the OWNER_LOGINS secret (never written in this public code)
OWNER_LOGINS = {x.strip() for x in (os.environ.get("OWNER_LOGINS") or "").split(",") if x.strip()}


def privacy(now):
    """Privacy & watchers check (11 Dec 2026). Returns (one summary line, [alerts]).
    - commits in the last 2 days signed by anyone other than the Bus Watch / bot addresses
    - site files containing any private term (names, email, phone...). The terms live ONLY in the PRIVATE_TERMS
      GitHub secret, comma separated, so this public code never contains them
    - anyone new starring, watching or forking the repo, or opening issues / pull requests / comments
    - GitHub page views (if the token is allowed to read them)"""
    import requests
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not tok:
        return "🔒 Privacy check: off (no GitHub token in this job)", []
    H = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}
    api = lambda path, **p: requests.get(f"https://api.github.com/repos/{REPO}/{path}", headers=H, params=p, timeout=30)
    alerts, bits = [], []
    since = (now - dt.timedelta(days=2)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        r = api("commits", since=since, per_page=100)
        bad = set()
        for c in r.json() if r.ok else []:
            for who in ("author", "committer"):
                e = (c.get("commit", {}).get(who) or {}).get("email", "")
                if e and e not in OK_AUTHORS:
                    bad.add(f"{(c['commit'][who].get('name') or '')[:20]} <{e[:3]}…>")
        if bad:
            alerts.append("🔴 Privacy: commits signed with an unexpected name/email: " + ", ".join(sorted(bad))[:200])
    except Exception as exc:
        bits.append(f"commits not checked ({type(exc).__name__})")
    terms = [t.strip().lower() for t in (os.environ.get("PRIVATE_TERMS") or "").split(",") if t.strip()]
    if terms:
        hits = []
        for dp, dn, fns in os.walk(ROOT):
            if any(x in dp for x in ("/.git", "/data/history", "/node_modules", "/cache")):
                continue
            for fn in fns:
                if not fn.endswith((".html", ".js", ".json", ".py", ".md", ".txt", ".yml", ".xml", ".csv")):
                    continue
                try:
                    txt = open(os.path.join(dp, fn), encoding="utf-8", errors="ignore").read().lower()
                except OSError:
                    continue
                if any(t in txt for t in terms):
                    hits.append(os.path.relpath(os.path.join(dp, fn), ROOT))
        if hits:
            alerts.append("🔴 Privacy: personal details found in site files: " + ", ".join(hits[:6]))
    else:
        bits.append("name check off: add the PRIVATE_TERMS secret")
    try:
        repo = requests.get(f"https://api.github.com/repos/{REPO}", headers=H, timeout=30).json()
        st, wa, fk = repo.get("stargazers_count", 0), repo.get("subscribers_count", 0), repo.get("forks_count", 0)
        who = []
        for path, key in (("stargazers", "login"), ("subscribers", "login"), ("forks", None)):
            r = api(path, per_page=50)
            for x in r.json() if r.ok else []:
                lg = (x.get("owner") or {}).get("login") if key is None else x.get(key)
                if lg and lg not in OWNER_LOGINS:
                    who.append(f"{lg} ({path[:-1] if path != 'forks' else 'fork'})")
        bits.append(f"{st} stars · {wa} watching · {fk} forks")
        if who:
            alerts.append("👀 Someone is following the GitHub repo: " + ", ".join(who[:8]))
        r = api("issues", state="all", since=since, per_page=50)
        new = [f"#{i['number']} by {i['user']['login']}" for i in (r.json() if r.ok else []) if i["user"]["login"] not in OWNER_LOGINS]
        r = api("issues/comments", since=since, per_page=50)
        new += [f"comment by {c['user']['login']}" for c in (r.json() if r.ok else []) if c["user"]["login"] not in OWNER_LOGINS
                and not c["user"]["login"].endswith("[bot]")]
        if new:
            alerts.append("👀 New issue/PR/comment on GitHub from someone else: " + ", ".join(new[:6]))
        tv = api("traffic/views")
        if tv.ok:
            v = tv.json()
            bits.append(f"repo page views 14 days: {v.get('count', 0)} ({v.get('uniques', 0)} people)")
    except Exception as exc:
        bits.append(f"watchers not checked ({type(exc).__name__})")
    return "🔒 Privacy: " + ("all clear" if not alerts else f"{len(alerts)} alert(s)") + (" · " + " · ".join(bits) if bits else ""), alerts


def inbox(now):
    import email
    import imaplib
    from email.header import decode_header, make_header
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        return None
    if user.strip().lower() != BUS_WATCH_INBOX.lower():
        return "other"   # never read another account's inbox; only the Bus Watch inbox is checked
    out = []
    since = (now - dt.timedelta(days=1)).strftime("%d-%b-%Y")
    with imaplib.IMAP4_SSL("imap.gmail.com", timeout=30) as im:
        im.login(user, pw)
        im.select("INBOX", readonly=True)
        _, ids = im.search(None, "SINCE", since)
        for num in ids[0].split()[-60:]:
            _, data = im.fetch(num, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            h = email.message_from_bytes(data[0][1])
            frm = str(make_header(decode_header(h.get("From", ""))))
            sub = str(make_header(decode_header(h.get("Subject", ""))))
            if user in frm or any(s in sub for s in SKIP_SUBJECTS):
                continue
            meta = re.search(r"@(facebookmail|meta|instagram|facebook)\.com", frm)
            flag = "🚩 likely phishing: " if PHISH.search(sub) and not meta else ""
            out.append(f"{flag}{frm[:60]} – {sub[:90]}")
    return out


# 13 Dec 2026: Facebook follower growth in the daily email. Numbers stay private: the daily history lives in
# cache/ (the Actions cache, never committed to this public repo) and only goes out in the email.
FB = "https://graph.facebook.com/v26.0"
FB_HIST = os.path.join(ROOT, "cache", "fb_followers.json")
FB_FIX = ("Facebook key can't read stats yet. Make a new Page token with read_insights and "
          "pages_read_user_content (keep the posting permissions), then replace the FB_PAGE_TOKEN secret.")


def fb_get(path, **params):
    import requests
    tok = (os.environ.get("FB_PAGE_TOKEN") or "").strip()
    try:
        r = requests.get(f"{FB}/{path}", params=params, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        return r.json()
    except Exception as exc:
        return {"error": {"message": type(exc).__name__}}


def fb_growth(now):
    """Returns (summary line, detail lines, problem or None). Never raises; never prints figures."""
    if not (os.environ.get("FB_PAGE_TOKEN") or "").strip():
        return None, [], None
    page = (os.environ.get("FB_PAGE_ID") or "").strip() or "1455302057670675"
    today = now.date()
    j = fb_get(page, fields="followers_count,fan_count")
    if "error" in j or j.get("followers_count") is None:
        return "👥 Facebook followers: couldn't read", [], FB_FIX if "permission" in str(j).lower() else None
    fol = n(j.get("followers_count"))
    hist = load(FB_HIST, {}) or {}
    hist[today.isoformat()] = fol
    hist = {k: v for k, v in hist.items() if k >= (today - dt.timedelta(days=60)).isoformat()}
    try:
        os.makedirs(os.path.dirname(FB_HIST), exist_ok=True)
        with open(FB_HIST, "w", encoding="utf-8") as fh:
            json.dump(hist, fh)
    except OSError:
        pass

    def back(days):
        return hist.get((today - dt.timedelta(days=days)).isoformat())
    bits = [f"{fol:,}"]
    for days, label in ((1, "in a day"), (7, "this week")):
        if back(days) is not None:
            bits.append(f"{fol - back(days):+d} {label}")
    if back(7) is not None and back(14) is not None:
        bits.append(f"{back(7) - back(14):+d} the week before")
    detail, problem = [], None
    # Daily new follows and reach for the last 7 days (needs read_insights)
    until = int(dt.datetime.combine(today + dt.timedelta(days=1), dt.time(), SYD).timestamp())
    since = until - 7 * 86400
    ins = {}
    for m in ("page_daily_follows_unique", "page_impressions_unique"):
        r = fb_get(f"{page}/insights", metric=m, period="day", since=since, until=until)
        if "error" in r:
            problem = FB_FIX
            continue
        vals = ((r.get("data") or [{}])[0]).get("values") or []
        ins[m] = sum(n(v.get("value")) for v in vals)
    if ins.get("page_daily_follows_unique") and back(7) is None:   # Meta often returns empty days: skip a bare 0
        bits.append(f"+{ins['page_daily_follows_unique']} new follows in 7 days")
    if "page_impressions_unique" in ins:
        detail.append(f"People reached in the last 7 days: {ins['page_impressions_unique']:,}")
    # Best posts of the last 7 days (needs pages_read_user_content)
    r = fb_get(f"{page}/published_posts", since=since, limit=50,
               fields="created_time,message,reactions.summary(total_count).limit(0),"
                      "comments.summary(total_count).limit(0),shares")
    if "error" in r:
        problem = FB_FIX
    else:
        posts = []
        for p in r.get("data") or []:
            eng = (n(((p.get("reactions") or {}).get("summary") or {}).get("total_count"))
                   + n(((p.get("comments") or {}).get("summary") or {}).get("total_count"))
                   + n((p.get("shares") or {}).get("count")))
            reach = fb_get(f"{p['id']}/insights", metric="post_impressions_unique")
            rv = n(((((reach.get("data") or [{}])[0]).get("values") or [{}])[0]).get("value")) if "error" not in reach else None
            msg = " ".join((p.get("message") or "(no text)").split())[:70]
            posts.append((rv if rv is not None else -1, eng, p.get("created_time", "")[:10], msg))
        posts.sort(reverse=True)
        if posts:
            detail.append("Best posts this week (reach, then likes + comments + shares):")
            for rv, eng, day, msg in posts[:5]:
                detail.append(f"• {day[8:10]}/{day[5:7]} – " + (f"reach {rv:,}, " if rv >= 0 else "") + f"{eng} interactions – {msg}")
    return "👥 Facebook followers: " + ", ".join(bits), detail, problem


def todays_posts(now):
    log = load(os.path.join(COPIES, "log.json"), [])
    today = now.date().isoformat()
    return [e for e in log if (e.get("posted_at") or "").startswith(today) and e.get("kind") in ("story", "summary", "weekly")]


def build(now):
    ph, bad1 = post_health(now)
    sh, bad2 = site_health(now)
    bad3 = checks(now)
    try:
        mail = inbox(now)
    except Exception as exc:
        mail, bad2 = None, bad2 + [f"⚠️ Inbox not checked: {type(exc).__name__}"]
    inbox_off = mail == "other"
    if inbox_off:
        mail = None
    try:
        pv_line, bad4 = privacy(now)
    except Exception as exc:
        pv_line, bad4 = f"🔒 Privacy check failed ({type(exc).__name__})", []
    try:
        fb_line, fb_detail, fb_problem = fb_growth(now)
    except Exception as exc:
        fb_line, fb_detail, fb_problem = f"👥 Facebook followers: check failed ({type(exc).__name__})", [], None
    issues = bad1 + bad2 + bad3 + bad4 + ([f"⚠️ {fb_problem}"] if fb_problem else [])
    rec = record(now)
    top = ([rec] if rec else []) + [ph, sh, numbers(now), "🔍 Checks: all good" if not bad3 else f"🔍 Checks: {len(bad3)} issue(s)", pv_line] + ([fb_line] if fb_line else [])
    if inbox_off:
        top.append("📬 Inbox: not checked here (check nbbuswatch@gmail.com yourself)")
    elif mail is not None:
        top.append(f"📬 Inbox: {len(mail)} new" + (f" ({sum(m.startswith('🚩') for m in mail)} look like phishing, don't click)" if any(m.startswith('🚩') for m in mail) else ""))
    subject = (f"Bus Watch daily – {now:%a %-d %b}: " + ("🔥 RECORD BAD DAY · " if rec else "")
               + ("All OK" if not issues else f"{len(issues)} thing{'s need' if len(issues) > 1 else ' needs'} you"))
    return subject, issues, top, mail or [], todays_posts(now), fb_detail


def render(now):
    subject, issues, top, mail, posts, fb_detail = build(now)
    plain = [subject, ""] + issues + ([""] if issues else []) + top + [""] + (["Facebook:"] + fb_detail + [""] if fb_detail else []) \
        + (["Inbox:"] + mail + [""] if mail else [])
    h = [f"<div style='font-family:sans-serif;font-size:15px'>"]
    h += [f"<p><b>{html.escape(x)}</b></p>" for x in issues]
    h += [f"<p>{html.escape(x)}</p>" for x in top]
    if fb_detail:
        h.append("<h3>Facebook this week</h3>" + "".join(f"<p>{html.escape(x)}</p>" for x in fb_detail))
    if mail:
        h.append("<h3>Inbox (last 24 h)</h3>" + "".join(f"<p>{html.escape(m)}</p>" for m in mail))
    imgs = []
    if posts:
        h.append("<h3>Today's posts to paste</h3>")
        for e in posts:
            h.append(f"<h4>{html.escape(e['kind'])} – {html.escape(e.get('posted_at', '')[11:16])} – Ref {html.escape(e.get('ref', ''))}</h4>")
            img = os.path.join(COPIES, e.get("image", "")) if e.get("image") else ""
            if img and os.path.exists(img):
                imgs.append(img)
                h.append(f"<img src='cid:att{len(imgs) - 1}' width='320'><br>")
            for label, key in (("Facebook", "facebook_text"), ("Instagram", "instagram_caption")):
                if e.get(key) and (key == "facebook_text" or e.get(key) != e.get("facebook_text")):
                    h.append(f"<p>{label}:</p><pre style='white-space:pre-wrap;background:#f4f6f8;padding:10px'>{html.escape(e[key])}</pre>")
                    plain += [f"--- {e['kind']} {label} ---", e[key], ""]
    h.append("</div>")
    return subject, "\n".join(plain), "".join(h), imgs


def email_report(now, test=False):
    import smtplib
    from email.message import EmailMessage
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        print("No GMAIL_USER / GMAIL_APP_PASSWORD: report not emailed")
        return False
    subject, plain, body, imgs = render(now)
    m = EmailMessage()
    if test:
        subject = "[Test] " + subject
    m["Subject"], m["From"], m["To"] = subject, f"Bus Watch <{user}>", BUS_WATCH_INBOX
    m.set_content(plain)
    m.add_alternative(body, subtype="html")
    part = m.get_payload()[1]
    for i, p in enumerate(imgs):
        with open(p, "rb") as fh:
            part.add_related(fh.read(), maintype="image", subtype="png", cid=f"<att{i}>", filename=os.path.basename(p))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as s:
        s.login(user, pw)
        s.send_message(m)
    print("Daily report emailed to the Bus Watch inbox:", subject)
    return True


if __name__ == "__main__":
    now = dt.datetime.now(SYD)
    if "--email" in sys.argv:
        if not email_report(now, test="--test" in sys.argv):
            sys.exit(1)
    else:
        s, p, _, imgs = render(now)
        print(p, "\nimages:", imgs)
