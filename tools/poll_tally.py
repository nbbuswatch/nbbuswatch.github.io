"""Facebook Page poll tally for Northern Beaches Bus Watch (added 8 Dec 2026).

Facebook doesn't let apps read votes on its built-in Page polls, so Bus Watch polls are ordinary posts where
people vote by commenting a number (1, 2, 3...) or a route number. (Reaction polls are supported too, but a
plain "like" of the post would count as a vote, so numbered comments are the default.)

data/social/polls.json lists the polls (ref, question, mode, options, status). This script:
  - finds each poll's Page post by its ref (the "🧾 Ref ..." line at the end of the post text), so nothing has
    to be entered by hand after posting; a "draft" poll found on the Page becomes "open"
  - counts reactions (mode "reactions") or comment votes (mode "comments", one vote per person, latest wins)
  - writes data/social/poll_results.json (read by the daily email report)
Only the Page post is counted: votes on copies pasted into Facebook groups can't be read.
Polls marked "closed" in polls.json are no longer re-counted, so their last tally stays as the result.
Usage: python tools/poll_tally.py   (needs FB_PAGE_TOKEN; FB_PAGE_ID optional)"""
import datetime as dt
import json
import os
import re
import sys

import requests

FB_API = "https://graph.facebook.com/v26.0"
PAGE_ID = "1455302057670675"
POLLS = "data/social/polls.json"
RESULTS = "data/social/poll_results.json"
REACTIONS = ["LIKE", "LOVE", "WOW", "HAHA", "SAD", "ANGRY", "CARE"]
try:
    from zoneinfo import ZoneInfo
    SYD = ZoneInfo("Australia/Sydney")
except Exception:  # pragma: no cover
    SYD = dt.timezone(dt.timedelta(hours=11))


def get(path, token, **params):
    params["access_token"] = token
    r = requests.get(f"{FB_API}/{path}", params=params, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(re.sub(r"access_token=[^&\s]+", "access_token=***", r.text[:300]))
    return r.json()


def find_posts(page, token, refs, pages=4):
    """ref -> {id, created_time, url} for Page posts whose text contains the ref."""
    found, after = {}, None
    for _ in range(pages):
        params = {"fields": "id,message,created_time,permalink_url", "limit": 50}
        if after:
            params["after"] = after
        data = get(f"{page}/posts", token, **params)
        for p in data.get("data", []):
            msg = p.get("message", "")
            for ref in refs:
                # exact ref only: BW-081226-0755-H must not match BW-081226-0755-H2
                if ref not in found and re.search(re.escape(ref) + r"(?![\w-])", msg):
                    found[ref] = {"id": p["id"], "created_time": p.get("created_time", ""),
                                  "url": p.get("permalink_url", "")}
        after = (data.get("paging", {}).get("cursors") or {}).get("after")
        if not after or len(found) == len(refs):
            break
    return found


def count_reactions(post_id, token):
    fields = ",".join(f"reactions.type({t}).limit(0).summary(total_count).as(r_{t.lower()})" for t in REACTIONS)
    data = get(post_id, token, fields=fields)
    return {t: (data.get(f"r_{t.lower()}", {}).get("summary") or {}).get("total_count", 0) for t in REACTIONS}


def all_comments(post_id, token):
    out, after = [], None
    while True:
        params = {"fields": "message,from,created_time", "limit": 100, "filter": "toplevel", "order": "chronological"}
        if after:
            params["after"] = after
        data = get(f"{post_id}/comments", token, **params)
        out += data.get("data", [])
        after = (data.get("paging", {}).get("cursors") or {}).get("after")
        if not after or not data.get("paging", {}).get("next"):
            return out


def comment_votes(comments, options):
    """One vote per person (their latest comment that names an option). options: {key: label}; a comment
    votes for a key if it contains that key as a whole word (case-insensitive), e.g. "199" or "B1".
    Comments with no from (Facebook hides it for some users) count as separate people."""
    latest, anon = {}, []
    for c in comments:
        msg = c.get("message", "")
        # the option named first in the comment wins ("3, waited over an hour" -> 3)
        found = [(m.start(), k) for k in options
                 for m in [re.search(r"(?<![\w.])" + re.escape(k) + r"(?![\w.])", msg, re.I)] if m]
        if not found:
            continue
        hit = min(found)[1]
        who = (c.get("from") or {}).get("id")
        if who:
            latest[who] = hit
        else:
            anon.append(hit)
    votes = {k: 0 for k in options}
    for k in list(latest.values()) + anon:
        votes[k] += 1
    return votes


COPIES_LOG = "data/social/copies/log.json"
MANUAL_REF = re.compile(r"🧾\s*Ref\s+(BW-\d{6}-\d{4}-H\d*)(?![\w-])")


def log_manual(page, token, pages=2):
    """Hand-made posts (refs ending -H, -H2...) found on the Page get logged in copies/log.json automatically,
    with the exact text that went up, its time and link. Added 11 Dec 2026, so hand-made posts never sit
    unlogged. Returns how many were added."""
    try:
        log = json.load(open(COPIES_LOG, encoding="utf-8"))
    except (OSError, ValueError):
        log = []
    have = {e.get("ref") for e in log}
    new, after = [], None
    for _ in range(pages):
        params = {"fields": "id,message,created_time,permalink_url", "limit": 50}
        if after:
            params["after"] = after
        data = get(f"{page}/posts", token, **params)
        for p in data.get("data", []):
            for ref in MANUAL_REF.findall(p.get("message", "")):
                if ref in have:
                    continue
                have.add(ref)
                t = dt.datetime.strptime(p["created_time"], "%Y-%m-%dT%H:%M:%S%z").astimezone(SYD)
                img = f"{ref}.png" if os.path.exists(os.path.join(os.path.dirname(COPIES_LOG), f"{ref}.png")) else ""
                new.append({"id": ref, "ref": ref, "kind": "manual", "posted_at": t.isoformat(timespec="minutes"),
                            "facebook_text": p.get("message", ""), "facebook_has_image": True, "image": img,
                            "facebook_post": p.get("permalink_url", ""), "logged_by": "found on Page"})
        after = (data.get("paging", {}).get("cursors") or {}).get("after")
        if not after:
            break
    if new:
        log = sorted(log + new, key=lambda e: e.get("posted_at", ""), reverse=True)   # newest first, like save_copy
        with open(COPIES_LOG, "w", encoding="utf-8") as f:
            json.dump(log, f, ensure_ascii=False, indent=1)
        print("Logged hand-made posts:", ", ".join(e["ref"] for e in new))
    return len(new)


def main():
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    page = os.environ.get("FB_PAGE_ID", "").strip() or PAGE_ID
    if not token:
        print("FB_PAGE_TOKEN not set: nothing to do")
        return 0
    try:
        log_manual(page, token)
    except Exception as exc:   # never stop the poll count
        print("Hand-made post log check failed:", str(exc)[:200])
    polls = json.load(open(POLLS, encoding="utf-8"))
    try:
        results = json.load(open(RESULTS, encoding="utf-8"))
    except (OSError, ValueError):
        results = {"polls": {}}
    live = [p for p in polls["polls"] if p.get("status") in ("draft", "open")]
    if not live:
        print("No open polls")
        return 0
    need = [p["ref"] for p in live if not p.get("post_id")]
    found = find_posts(page, token, need) if need else {}
    changed_polls = False
    now = dt.datetime.now(SYD).isoformat(timespec="minutes")
    for p in live:
        if not p.get("post_id") and p["ref"] in found:
            p.update(post_id=found[p["ref"]]["id"], posted_at=found[p["ref"]]["created_time"],
                     url=found[p["ref"]]["url"], status="open")
            changed_polls = True
        if not p.get("post_id"):
            continue
        try:
            if p["mode"] == "reactions":
                raw = count_reactions(p["post_id"], token)
                votes = {o["reaction"]: raw.get(o["reaction"], 0) for o in p["options"]}
                opts = {o["reaction"]: o["label"] for o in p["options"]}
                ncom = None
            else:
                opts = {o["key"]: o["label"] for o in p["options"]}
                coms = all_comments(p["post_id"], token)
                votes, ncom = comment_votes(coms, opts), len(coms)
        except RuntimeError as exc:
            print(f"{p['ref']}: not counted: {exc}")
            continue
        total = sum(votes.values())
        rows = sorted(({"option": opts[k], "key": k, "votes": v, "pct": round(100 * v / total) if total else 0}
                       for k, v in votes.items()), key=lambda r: -r["votes"])
        results["polls"][p["ref"]] = {"question": p["question"], "mode": p["mode"], "status": p["status"],
                                      "url": p.get("url", ""), "posted_at": p.get("posted_at", ""),
                                      "counted_at": now, "total": total, "comments": ncom, "results": rows}
        print(p["ref"], total, "votes", [(r["option"], r["votes"]) for r in rows])
    for p in polls["polls"]:   # keep closed status in step in the results file
        if p.get("status") == "closed" and p["ref"] in results["polls"]:
            results["polls"][p["ref"]]["status"] = "closed"
    results["updated"] = now
    if changed_polls:
        with open(POLLS, "w", encoding="utf-8") as f:
            json.dump(polls, f, ensure_ascii=False, indent=1)
    with open(RESULTS, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
