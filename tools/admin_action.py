"""Carry out one button press from the admin page (run by .github/workflows/admin.yml).

Security: the admin page's key can only start that workflow; it can't change any file itself.
This script is the only thing that runs, and it can only write these control files:
  data/social/run_now.txt   post now (summary / story / weekly)
  data/social/ig_only.txt   skip today's Facebook story
  data/social/paused.txt    pause / resume automatic posts
  events.json               mark or unmark a day on the charts (strike, storm...)
plus one line in data/admin_log.csv saying what was done and when (no names: the repo is public). It never touches the figures:
cancellations, trips, daily history and everything else in data/ are written only by collector.py.
"""
import csv
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SOCIAL = os.path.join(ROOT, "data", "social")
EVENTS = os.path.join(ROOT, "events.json")
LOG = os.path.join(ROOT, "data", "admin_log.csv")
SYD = ZoneInfo("Australia/Sydney")

ACTIONS = {
    "post_now_daily": "Post today's daily summary now",
    "post_now_story": "Post the morning story now",
    "post_now_weekly": "Post the weekly review now",
    "skip_fb_story_today": "Skip today's Facebook story (Instagram only)",
    "pause_posts_today": "Pause automatic posts for the rest of today",
    "pause_posts": "Pause automatic posts until resumed",
    "resume_posts": "Resume automatic posts",
    "mark_day": "Mark a day on the charts",
    "unmark_day": "Remove a marked day",
}


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def clean_note(s):
    s = re.sub(r"[\x00-\x1f\x7f<>]", " ", s or "")
    return re.sub(r"\s+", " ", s).strip()[:80]


def check_date(s, today):
    try:
        d = dt.date.fromisoformat((s or "").strip())
    except ValueError:
        sys.exit("Date must look like 2026-12-04")
    if not (dt.date(2026, 11, 26) <= d <= today + dt.timedelta(days=60)):
        sys.exit("Date must be between 26 Nov 2026 and 60 days from now")
    return d.isoformat()


def main():
    action = os.environ.get("ADMIN_ACTION", "")
    if action not in ACTIONS:
        sys.exit(f"Unknown action: {action!r}")
    now = dt.datetime.now(SYD)
    today = now.date()
    detail = ""
    if action.startswith("post_now_"):
        kind = {"daily": "summary", "story": "story", "weekly": "weekly"}[action.rsplit("_", 1)[1]]
        write(os.path.join(SOCIAL, "run_now.txt"), kind + "\n")
    elif action == "skip_fb_story_today":
        write(os.path.join(SOCIAL, "ig_only.txt"), today.isoformat() + "\n")
    elif action == "pause_posts_today":
        write(os.path.join(SOCIAL, "paused.txt"), today.isoformat() + "\n")
    elif action == "pause_posts":
        write(os.path.join(SOCIAL, "paused.txt"), "indefinite\n")
    elif action == "resume_posts":
        write(os.path.join(SOCIAL, "paused.txt"), "resumed\n")
    elif action in ("mark_day", "unmark_day"):
        day = check_date(os.environ.get("ADMIN_DATE"), today)
        with open(EVENTS) as f:
            ev = json.load(f)
        ev["events"] = [e for e in ev.get("events", []) if e.get("date") != day]
        if action == "mark_day":
            note = clean_note(os.environ.get("ADMIN_NOTE"))
            if not note:
                sys.exit("A note is needed, e.g. 'Storm' or 'Industrial action'")
            ev["events"].append({"date": day, "note": note})
            detail = f"{day}: {note}"
        else:
            detail = day
        ev["events"].sort(key=lambda e: e["date"])
        write(EVENTS, json.dumps(ev, indent=2) + "\n")
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "action", "detail"])
        w.writerow([now.isoformat(timespec="seconds"), action, detail])
    print(f"{ACTIONS[action]} {detail}".strip())


if __name__ == "__main__":
    main()
