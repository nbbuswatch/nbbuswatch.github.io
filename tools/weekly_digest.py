"""Monday morning email: how the Page and site did last week.

Secrets (GitHub repo > Settings > Secrets > Actions):
  GMAIL_USER, GMAIL_APP_PASSWORD   - Gmail account + app password used to send (required)
  (always sent to the Bus Watch inbox, DIGEST_INBOX below)
  FB_PAGE_ID, FB_PAGE_TOKEN        - already set up for posting
  GOATCOUNTER_TOKEN                - optional, gives weekly visits + top pages
Anything missing is skipped; the email still goes out with whatever worked.
Private numbers stay out of the repo (it's public): only the follower/visit totals used for
week-on-week change are kept, in the Actions cache (not committed).
Run: python tools/weekly_digest.py [--dry]
"""
import json, os, smtplib, sys

DIGEST_INBOX = "nbbuswatch@gmail.com"   # Bus Watch's own inbox
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, ".digest_state.json")   # cached between runs, never committed
FB = "https://graph.facebook.com/v26.0"
GC = "https://nbbuswatch.goatcounter.com"
SYD = timezone(timedelta(hours=11))
SITE = "https://nbbuswatch.github.io"
GSC = "https://search.google.com/search-console/performance/search-analytics?resource_id=https%3A%2F%2Fnbbuswatch.github.io%2F"


def change(now, before):
    if now is None or before is None:
        return ""
    d = now - before
    return f" ({'+' if d >= 0 else ''}{d:,} on last week)"


def facebook(since):
    page = os.environ.get("FB_PAGE_ID", "").strip() or "1455302057670675"   # Bus Watch Page (public id)
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not (page and token):
        return {"error": "FB_PAGE_TOKEN secret not available"}
    out = {}
    r = requests.get(f"{FB}/{page}", params={"fields": "followers_count,fan_count", "access_token": token}, timeout=30).json()
    out["followers"] = r.get("followers_count", r.get("fan_count"))
    if "error" in r:
        out["error"] = r["error"].get("message", "")
    # photo posts don't always show under /posts, so try the other Page feeds too
    for edge in ("published_posts", "posts", "feed"):
        r = requests.get(f"{FB}/{page}/{edge}", timeout=30, params={
            "since": int(since.timestamp()), "limit": 50, "access_token": token,
            "fields": "message,created_time,permalink_url,shares,reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0)"}).json()
        print(f"fb {edge}: {len(r.get('data', []))} posts", (r.get("error") or {}).get("message", ""))
        if r.get("data"):
            break
    posts = []
    for p in r.get("data", []):
        react = p.get("reactions", {}).get("summary", {}).get("total_count", 0)
        comm = p.get("comments", {}).get("summary", {}).get("total_count", 0)
        share = p.get("shares", {}).get("count", 0)
        posts.append({"text": (p.get("message") or "").split("\n")[0][:70], "url": p.get("permalink_url", ""),
                      "react": react, "comm": comm, "share": share, "score": react + 2 * comm + 3 * share})
    out["posts"] = posts
    if "error" in r and "error" not in out:
        out["error"] = r["error"].get("message", "")
    return out


def visits(start, end):
    out = {}
    try:
        out["total"] = int(requests.get(f"{GC}/counter/TOTAL.json", timeout=20).json()["count"].replace(",", "").replace(" ", ""))
    except Exception:
        pass
    tok = os.environ.get("GOATCOUNTER_TOKEN")
    if tok:
        h = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
        q = {"start": start.strftime("%Y-%m-%dT00:00:00Z"), "end": end.strftime("%Y-%m-%dT00:00:00Z")}
        try:
            out["week"] = requests.get(f"{GC}/api/v0/stats/total", headers=h, params=q, timeout=30).json().get("total")
            hits = requests.get(f"{GC}/api/v0/stats/hits", headers=h, params={**q, "limit": 6}, timeout=30).json().get("hits", [])
            out["pages"] = [(x.get("path"), x.get("count")) for x in hits]
            refs = requests.get(f"{GC}/api/v0/stats/toprefs", headers=h, params={**q, "limit": 5}, timeout=30).json().get("stats", [])
            out["refs"] = [(x.get("name") or "Direct / unknown", x.get("count")) for x in refs]
        except Exception as e:
            out["err"] = str(e)
    return out


def bus():
    try:
        s = json.load(open(os.path.join(ROOT, "data", "summary.json")))
        t = s["totals"]["7"]
        worst = s.get("league", [])[:3]
        return t, worst
    except Exception:
        return None, []


def network_changes(since):
    try:
        log = json.load(open(os.path.join(ROOT, "data", "history", "network_changes.json")))
    except Exception:
        return None
    return [c for c in log if c.get("date", "") >= since.strftime("%Y-%m-%d")]


def main(dry=False):
    now = datetime.now(SYD)
    end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=7)
    try:
        prev = json.load(open(STATE))
        # only compare against a run from roughly a week ago, not a test run minutes earlier
        if now.timestamp() - prev.get("at", 0) < 6 * 86400:
            prev = prev.get("prev", {})
            if now.timestamp() - prev.get("at", 0) < 6 * 86400:
                prev = {}
    except Exception:
        prev = {}
    try:
        saved = json.load(open(STATE))
    except Exception:
        saved = {}
    fb, gc = None, {}
    try:
        fb = facebook(start)
    except Exception as e:
        fb = {"error": str(e)}
    try:
        gc = visits(start, end)
    except Exception:
        pass
    t, worst = bus()

    L = [f"Bus Watch weekly numbers, {start:%-d %b} to {(end - timedelta(days=1)):%-d %b}", ""]
    L.append("FACEBOOK PAGE")
    if fb and fb.get("followers") is not None:
        L.append(f"Followers: {fb['followers']:,}{change(fb['followers'], prev.get('followers'))}")
        posts = sorted(fb.get("posts", []), key=lambda p: -p["score"])
        if not posts and fb.get("error"):
            L.append("Post likes/comments: not available yet (token needs the pages_read_user_content permission)")
        if posts:
            L.append(f"Posts: {len(posts)} | likes {sum(p['react'] for p in posts)} | comments {sum(p['comm'] for p in posts)} | shares {sum(p['share'] for p in posts)}")
            b = posts[0]
            L.append(f"Best post: \"{b['text']}\" - {b['react']} likes, {b['comm']} comments, {b['share']} shares")
            L.append(f"  {b['url']}")
            if len(posts) > 1:
                w = posts[-1]
                L.append(f"Weakest: \"{w['text']}\" - {w['react']} likes, {w['comm']} comments, {w['share']} shares")
    else:
        L.append("Couldn't read Facebook this week" + (f": {fb.get('error')}" if fb and fb.get("error") else "."))
    L += ["", "WEBSITE"]
    if gc.get("week") is not None:
        L.append(f"Visits this week: {gc['week']:,}{change(gc['week'], prev.get('week'))}")
    if gc.get("total") is not None:
        L.append(f"All-time visits: {gc['total']:,}" + (f" ({gc['total'] - prev['total']:,} this week)" if prev.get("total") is not None and gc.get("week") is None else ""))
    if gc.get("pages"):
        L.append("Top pages: " + ", ".join(f"{p} ({c})" for p, c in gc["pages"]))
    if gc.get("refs"):
        L.append("Where visitors came from: " + ", ".join(f"{n} ({c})" for n, c in gc["refs"]))
    L += ["", "GOOGLE SEARCH", f"Searches, clicks and rankings: {GSC}"]
    if t:
        L += ["", "THE BUSES (last 7 days)",
              f"{t['cancelled']:,} of {t['scheduled']:,} trips cancelled ({t['cancel_pct']}%), {t['late_pct']}% left late"]
        if worst:
            L.append("Worst routes: " + ", ".join(f"{w['route']} ({w['cancel_pct']}%)" for w in worst))
    nc = network_changes(start)
    L += ["", "NETWORK CHANGES (TfNSW routes, operators, depots)"]
    if nc is None:
        L.append("Change log not started yet.")
    elif not nc:
        L.append("No changes spotted this week.")
    else:
        L += [f"- {c['date'][8:]}/{c['date'][5:7]}: {c['text']}" for c in nc[:25]]
        if len(nc) > 25:
            L.append(f"...and {len(nc) - 25} more")
        L.append("Routes and operators update on the site automatically; depot changes are worth a sanity check.")
    L += ["", f"Site: {SITE}"]
    body = "\n".join(L)

    state = {"at": now.timestamp(), "followers": fb.get("followers") if fb else None, "week": gc.get("week"), "total": gc.get("total")}
    # keep the last week-old snapshot so extra test runs don't wipe the comparison
    if saved and now.timestamp() - saved.get("at", 0) < 6 * 86400:
        state["prev"] = saved.get("prev", {})
    else:
        state["prev"] = {k: v for k, v in saved.items() if k != "prev"}
    with open(STATE, "w") as f:
        json.dump(state, f)
    if dry:
        print(body)
        return
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not (user and pw):
        print(body)
        print("\nNo GMAIL_USER / GMAIL_APP_PASSWORD secrets, so nothing was emailed.")
        return
    msg = MIMEText(body)
    msg["Subject"] = f"Bus Watch weekly numbers - {now:%-d %b}"
    msg["From"] = f"Bus Watch <{user}>"
    msg["To"] = DIGEST_INBOX
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(user, pw)
        s.send_message(msg)
    print("digest emailed")


if __name__ == "__main__":
    main("--dry" in sys.argv)
