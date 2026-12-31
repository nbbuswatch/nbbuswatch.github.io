"""The ONE daily Bus Watch email (17 Dec 2026, his ask: "roll all other bus related updates into 1 daily email",
"group related issues or tasks").

Sent at 9am from post_social.py auto, to the Bus Watch inbox. Grouped by topic:
  Needs you           anything to fix, first
  Yesterday           figures, posts, site, checks, privacy, Facebook growth (was the 6:13pm report)
  Group posts         ready to paste (Mondays: last week's roundup) (was the separate 9am email)
  Posts since the last email   copies of the story / Reel, when logged
  Timetable changes, Weekly numbers, Run-time reports, Other   whatever other jobs queued in tools/mail_outbox.py
If the attachments are too big for one Gmail message (25 MB), the queued files follow in a second email
marked "part 2".

  python tools/daily_email.py           print what would go out (doesn't touch the outbox)
  python tools/daily_email.py --test    email a [Test] copy; the outbox is read but NOT cleared
"""
import datetime as dt
import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily_report as R   # noqa: E402
import mail_outbox   # noqa: E402

SYD = R.SYD
LIMIT = 23_000_000   # bytes of email after base64; Gmail refuses over 25 MB


def post_health(now):
    """Yesterday's Reel (and Saturday time-lapse / Monday weekly) plus this morning's 6:45am story."""
    st = R.load(os.path.join(R.SOC, "posted.json"), {})
    fb, ig = st.get("facebook", {}), st.get("instagram", {})
    today = now.date()
    y = today - dt.timedelta(days=1)
    items, bad = [], []
    if fb.get("token", {}).get("state") == "dead":
        bad.append("🔴 Facebook token dead: replace FB_PAGE_TOKEN in GitHub secrets")
    try:   # 30 Dec 2026: only check posts that are switched on (daily stats are off the Page and Instagram)
        import post_social as PS
        on = PS.posting_on
    except Exception:
        on = lambda k, d: True
    want = []
    if on("summary", y):
        want.append(("summary", "yesterday's Reel", y))
    if y.weekday() == 5 and on("timelapse", y):
        want.append(("timelapse", "Saturday 10am post", y))   # slot key; from 26 Dec 2026 a rotation (saturday_posts.py)
    if y.weekday() == 0:
        want.append(("weekly", "Monday weekly", y))
    if on("story", today):
        want.append(("story", "6:45am story", today))
    for k, name, d in want:
        ds = d.isoformat()
        if fb.get(k) == ds or (fb.get(k) or "") > ds:
            igr = ig.get(k, "")
            ok_ig = igr.startswith(ds) and " ok" in igr
            fb_only = igr.startswith(ds) and "Facebook only" in igr   # 29 Dec 2026: kept off Instagram on purpose
            items.append(f"{name} ✅" + ("" if ok_ig else " (Facebook only)" if fb_only else " (Instagram not confirmed)"))
            if not ok_ig and not fb_only:
                bad.append(f"⚠️ {name} went up on Facebook but Instagram didn't confirm: {igr[17:120] or 'no record'}")
        elif k == "story" and (now.hour, now.minute) < (7, 15):
            items.append(f"{name} not out yet")
        else:
            tries = fb.get(f"{k}_tries", {}).get(ds, 0)
            err = fb.get("last_error", "")
            items.append(f"{name} ❌")
            bad.append(f"🔴 {name} didn't go up ({tries} tries)" + (f". Last error: {err[17:170]}" if err.startswith(ds) else ""))
    dbl = fb.get("doubles", {})
    if dbl.get("date") in (y.isoformat(), today.isoformat()) and dbl.get("issues"):
        bad.append("⚠️ Possible double post: " + "; ".join(map(str, dbl["issues"]))[:200])
    return "📣 Posts: " + (" · ".join(items) or "no automatic posts were due (daily stats are off)"), bad


def posts_since(since_iso):
    log = R.load(os.path.join(R.COPIES, "log.json"), []) or []
    return [e for e in log if e.get("kind") in ("story", "summary", "weekly", "timelapse", "showdown", "route", "cdc")
            and (e.get("posted_at") or "") > since_iso]


class Mail:
    """Collects grouped sections, then builds the email."""

    def __init__(self):
        self.plain, self.html, self.inline, self.attach = [], [], [], []

    def heading(self, title):
        self.plain += ["", title.upper(), "-" * len(title)]
        self.html.append(f"<h2 style='font-family:sans-serif;border-bottom:2px solid #1f3a5f;padding-bottom:4px;margin-top:28px'>"
                         f"{html.escape(title)}</h2>")

    def sub(self, title):
        self.plain += ["", title]
        self.html.append(f"<h3 style='font-family:sans-serif;margin-bottom:4px'>{html.escape(title)}</h3>")

    def lines(self, xs, bold=False):
        for x in xs:
            self.plain.append(x)
            t = html.escape(x)
            self.html.append(f"<p style='font-family:sans-serif;font-size:15px;margin:6px 0'>{'<b>' + t + '</b>' if bold else t}</p>")

    def pre(self, text):
        self.plain += [text]
        self.html.append(f"<pre style='white-space:pre-wrap;font-family:Arial,sans-serif;font-size:14px;"
                         f"background:#f4f6f8;padding:10px'>{html.escape(text)}</pre>")

    def raw(self, plain, body):
        self.plain.append(plain)
        self.html.append(body)


def build(now, since_iso, queued, groups):
    """Returns (subject, Mail, queued items that carry files)."""
    y = now.date() - dt.timedelta(days=1)
    ylabel = f"Yesterday, {y:%a %-d %b}"
    ph, bad1 = post_health(now)
    sh, bad2 = R.site_health(now)
    bad3 = R.checks(now)
    try:
        pv_line, bad4 = R.privacy(now)
    except Exception as exc:
        pv_line, bad4 = f"🔒 Privacy check failed ({type(exc).__name__})", []
    try:
        fb_line, fb_detail, fb_problem = R.fb_growth(now)
    except Exception as exc:
        fb_line, fb_detail, fb_problem = f"👥 Facebook followers: check failed ({type(exc).__name__})", [], None
    try:
        mail = R.inbox(now)
    except Exception:
        mail = None
    mail = None if mail == "other" else mail
    issues = bad1 + bad2 + bad3 + bad4 + ([f"⚠️ {fb_problem}"] if fb_problem else [])
    if groups is None:
        issues.append("⚠️ Today's group posts couldn't be made. Run tools/group_posts.py by hand if you want them today.")
    rec = R.record(now, y, "yesterday")
    subject = (f"Bus Watch daily – {now:%a %-d %b}: " + ("🔥 RECORD BAD DAY · " if rec else "")
               + ("All OK" if not issues else f"{len(issues)} thing{'s need' if len(issues) > 1 else ' needs'} you"))

    M = Mail()
    M.html.append("<div style='max-width:700px'>")
    M.lines([subject])
    have = [t for t, on in (("group posts", bool(groups)),
                            *[(mail_outbox.TOPICS.get(k, "other").lower(), any(q["topic"] == k for q in queued))
                              for k in mail_outbox.TOPICS]) if on]
    if have:
        M.lines(["In this email: " + ", ".join(["yesterday's report"] + have) + "."])
    if groups == [] and now.weekday() not in (0, 2, 4):   # group posts are Mon, Wed, Fri only (25 Dec 2026)
        nxt = {1: "Wednesday", 3: "Friday", 5: "Monday", 6: "Monday"}[now.weekday()]
        M.lines([f"No group posts today. They come Mon, Wed and Fri, next on {nxt}."])

    M.heading(f"Needs you ({len(issues)})" if issues else "Needs you: nothing today")
    if issues:
        M.lines(issues, bold=True)

    M.heading(ylabel)
    M.lines(([rec] if rec else []) + [R.numbers(now, y, "Yesterday"), ph, sh,
             "🔍 Checks: all good" if not bad3 else f"🔍 Checks: {len(bad3)} issue(s)", pv_line]
            + ([fb_line] if fb_line else []))
    if fb_detail:
        M.sub("Facebook this week")
        M.lines(fb_detail)
    if mail:
        M.sub("Bus Watch inbox, last 24 hours")
        M.lines(mail)

    if groups:
        M.heading("Weekly roundup posts to paste" if groups[0].get("weekly")
                  else f"Group posts to paste ({groups[0]['span']})" if groups[0].get("span") else "Group posts to paste")
        import group_posts
        gp_plain, gp_html, inline, attach = group_posts.render(groups)
        M.raw(gp_plain, gp_html)
        M.inline += inline
        M.attach += [(name, open(path, "rb").read()) for name, path in attach]

    copies = posts_since(since_iso)
    if copies:
        M.heading("Posts since the last email")
        for i, e in enumerate(copies):
            M.sub(f"{e['kind']} · {e.get('posted_at', '')[:16].replace('T', ' ')} · Ref {e.get('ref', '')}")
            img = os.path.join(R.COPIES, e.get("image", "")) if e.get("image") else ""
            if img and os.path.exists(img):
                M.inline.append((f"copy{i}", img))
                M.raw("", f"<img src='cid:copy{i}' width='320'><br>")
            for label, key in (("Facebook", "facebook_text"), ("Instagram", "instagram_caption")):
                if e.get(key) and (key == "facebook_text" or e.get(key) != e.get("facebook_text")):
                    M.lines([f"{label}:"])
                    M.pre(e[key])

    with_files = []
    order = list(mail_outbox.TOPICS) + sorted({q["topic"] for q in queued} - set(mail_outbox.TOPICS))
    for topic in order:
        qs = sorted((q for q in queued if q["topic"] == topic), key=lambda q: q.get("at", 0))
        if not qs:
            continue
        M.heading(mail_outbox.TOPICS.get(topic, "Other"))
        for q in qs:
            t = q["subject"].replace("Bus Watch ", "", 1)
            M.sub(t[:1].upper() + t[1:])
            if q.get("html"):
                M.raw(q["text"], q["html"])
            else:
                M.pre(q["text"])
            if q["file_data"]:
                M.lines(["Attached: " + ", ".join(name for name, _ in q["file_data"])])
                with_files.append(q)
    M.html.append("</div>")
    return subject, M, with_files


def _message(user, subject, M, files):
    from email.message import EmailMessage
    import mimetypes
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = subject, f"Bus Watch <{user}>", mail_outbox.INBOX
    m.set_content("\n".join(M.plain))
    m.add_alternative("".join(M.html), subtype="html")
    part = m.get_payload()[1]
    for cid, path in M.inline:
        with open(path, "rb") as fh:
            part.add_related(fh.read(), maintype="image", subtype="png", cid=f"<{cid}>", filename=os.path.basename(path))
    for name, data in files:
        mt = (mimetypes.guess_type(name)[0] or "application/octet-stream").split("/")
        m.add_attachment(data, maintype=mt[0], subtype=mt[1], filename=name)
    return m


def send(now, since_iso=None, test=False):
    """Build and send. Returns the group posts list ([] if none) when sent, None if it wasn't."""
    import smtplib
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        print("No GMAIL_USER / GMAIL_APP_PASSWORD: daily email not sent")
        return None
    since_iso = since_iso or (now - dt.timedelta(days=1)).isoformat(timespec="minutes")
    try:
        import group_posts
        groups = group_posts.make_all(now)
    except Exception as exc:
        print("Group posts failed:", type(exc).__name__, str(exc)[:200])
        groups = None
    ob = mail_outbox.Outbox()
    try:
        try:
            queued = ob.take()
        except Exception as exc:   # never let the outbox stop the email; items wait for tomorrow
            print("Outbox not read:", type(exc).__name__)
            queued = []
        subject, M, with_files = build(now, since_iso, queued, groups)
        if test:
            subject = "[Test] " + subject
        files = list(M.attach) + [f for q in with_files for f in q["file_data"]]
        size = lambda fs: sum(len(d) for _, d in fs) + sum(os.path.getsize(p) for _, p in M.inline)
        part2 = []
        while with_files and size(files) * 1.37 > LIMIT:   # too big for one Gmail: queued files go in part 2
            q = max(with_files, key=lambda q: sum(len(d) for _, d in q["file_data"]))
            with_files.remove(q)
            part2.append(q)
            files = [f for f in files if not any(f is g for g in q["file_data"])]
        if part2:
            M.plain.append("\nThe attached files for " + ", ".join(q["subject"] for q in part2)
                           + " were too big to fit, so they follow in a second email (part 2).")
            M.html.insert(-1, "<p style='font-family:sans-serif'><i>Some attachments were too big for one email, "
                              "so they follow in a second email marked part 2.</i></p>")
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=300) as s:
            s.login(user, pw)
            s.send_message(_message(user, subject, M, files))
            for q in part2:
                P = Mail()
                P.lines([f"Part 2 of today's Bus Watch daily email: the files for {q['subject']}."])
                s.send_message(_message(user, f"{subject} (part 2: {q['subject'].replace('Bus Watch ', '', 1)})", P, q["file_data"]))
        print("Daily email sent:", subject, f"({len(queued)} queued item(s))")
        if queued and not test:
            ob.clear(queued)
        return groups or []
    finally:
        ob.close()


if __name__ == "__main__":
    now = dt.datetime.now(SYD)
    if "--test" in sys.argv:
        sys.exit(0 if send(now, test=True) is not None else 1)
    try:
        import group_posts
        groups = group_posts.make_all(now)
    except Exception as exc:
        print("Group posts failed:", exc)
        groups = None
    ob = mail_outbox.Outbox()
    try:
        s, M, wf = build(now, (now - dt.timedelta(days=1)).isoformat(timespec="minutes"), ob.take(), groups)
    finally:
        ob.close()
    print(s)
    print("\n".join(M.plain))
    print("\ninline images:", [c for c, _ in M.inline], "attachments:", [n for n, _ in M.attach])
