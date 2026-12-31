#!/usr/bin/env python3
"""Morning vs evening test for the daily Reel (27 Dec 2026 to 10 Jan 2027).

  python3 tools/time_test.py <export.csv> [more.csv ...]

Give it fresh Meta Business Suite exports (Instagram Reels / posts, and Facebook video stats).
It reads when each Reel went out (Meta's export times are US Pacific; they are turned into Sydney time),
keeps the test days in post_social.TIME_TEST, and compares the morning (8am) posts with the evening
(5:30pm, Sun 6pm) ones: views, reach, likes or reactions, comments, shares and follows, per post.
Small numbers: with 3 posts a side, a gap under about a third is likely luck. Prints a short table.
"""
import csv
import datetime as dt
import os
import statistics
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SYD, PT = ZoneInfo("Australia/Sydney"), ZoneInfo("America/Los_Angeles")


def test_days():
    import post_social
    return post_social.TIME_TEST


def num(v):
    try:
        return float(str(v).replace(",", "")) if str(v).strip() else 0.0
    except ValueError:
        return 0.0


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return None, []
    cols = rows[0].keys()
    if "3-second video views" in cols:
        kind = "Facebook video"
        pick = {"views": "3-second video views", "reach": "3-second viewers", "likes": "Reactions",
                "comments": "Comments", "shares": "Shares", "follows": None}
    elif "Views" in cols and "Reach" in cols:
        kind = "Instagram"
        pick = {"views": "Views", "reach": "Reach", "likes": "Likes", "comments": "Comments" if "Comments" in cols else "Replies",
                "shares": "Shares", "follows": "Follows" if "Follows" in cols else None}
    else:
        return None, []
    out = []
    for r in rows:
        if "Post type" in r and "story" in (r.get("Post type") or "").lower():
            continue   # stories aren't part of the test
        try:
            t = dt.datetime.strptime(r["Publish time"], "%m/%d/%Y %H:%M").replace(tzinfo=PT).astimezone(SYD)
        except (KeyError, ValueError):
            continue
        out.append({"when": t, **{k: num(r.get(c)) if c else 0.0 for k, c in pick.items()},
                    "text": (r.get("Description") or r.get("Title") or "").split("\n")[0][:60]})
    return kind, out


def main(paths):
    days = test_days()
    seen = {}
    for p in paths:
        kind, rows = read(p)
        if not kind:
            print(f"Skipped {os.path.basename(p)}: not an Instagram or Facebook video export")
            continue
        for r in rows:
            d = r["when"].date().isoformat()
            slot = "am" if r["when"].hour < 12 else "pm"
            if days.get(d) != slot:
                continue
            seen[(kind, d, slot, r["when"].strftime("%H:%M"))] = r   # same post in two files counts once
    if not seen:
        print("No test posts found. The test runs 29 Dec 2026 to 10 Jan 2027; export a date range that covers it.")
        return 1
    for kind in sorted({k[0] for k in seen}):
        print(f"\n{kind}")
        for (_, d, slot, hm), r in sorted((k, v) for k, v in seen.items() if k[0] == kind):
            print(f"  {d} {hm} {'morning' if slot == 'am' else 'evening'}: {r['views']:.0f} views, {r['reach']:.0f} reach, "
                  f"{r['likes']:.0f} likes, {r['comments']:.0f} comments, {r['shares']:.0f} shares  {r['text']}")
        for m in ("views", "reach", "likes", "comments", "shares", "follows"):
            am = [r[m] for k, r in seen.items() if k[0] == kind and k[2] == "am"]
            pm = [r[m] for k, r in seen.items() if k[0] == kind and k[2] == "pm"]
            if not am or not pm or not (sum(am) + sum(pm)):
                continue
            a, b = statistics.mean(am), statistics.mean(pm)
            better = "morning" if a > b else "evening" if b > a else "neither"
            print(f"  {m:9} morning {a:6.1f} vs evening {b:6.1f} per post ({len(am)} v {len(pm)} posts) -> {better}")
    print("\nCaution: 3 posts a side over the holidays is a small sample. Treat a gap under about a third as a draw.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
