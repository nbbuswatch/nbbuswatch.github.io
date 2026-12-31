#!/usr/bin/env python3
"""Version numbers for the site (owner asked 29 Dec 2026).

CHANGELOG.md is the record of releases. Each release heading reads
    ## v1.64 (29 Dec 2026): Short title
Launch (26 Nov 2026) is v1.0 and every release after it adds one to the second number.

To add a release, put a new heading at the top of CHANGELOG.md with just a title,
    ## Short title
(or the old style "## vYYYY.MM.DD: Short title"), then run
    python tools/version.py
It numbers the new heading with the next version and today's Sydney date, and copies the
newest version into the small line at the bottom of index.html (between <!--ver--> and <!--/ver-->).
The version workflow (.github/workflows/version.yml) also runs it whenever CHANGELOG.md is pushed,
so the number moves on by itself even if this step is forgotten.

To start a new major version, write the heading as "## v2.0: Title" and later ones carry on from 2.1.
Run with --check to only report (exit 1 if anything would change).
"""
import datetime as dt
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOG = ROOT / "CHANGELOG.md"
PAGES = [ROOT / "index.html"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

NEW = re.compile(r"^## v(\d+)\.(\d+) \((\d{1,2}) ([A-Z][a-z]{2}) (\d{4})\): (.+)$")
OLD = re.compile(r"^## v(\d{4})\.(\d{2})\.(\d{2})(?:-\d+)?: (.+)$")
MAJOR = re.compile(r"^## v(\d+)\.0: (.+)$")


def sydney_today():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("Australia/Sydney")).date()
    except Exception:
        return (dt.datetime.utcnow() + dt.timedelta(hours=10)).date()


def parse(line):
    """Return (forced_major or None, date or None, title) for a release heading."""
    m = NEW.match(line)
    if m:
        d = dt.date(int(m[5]), MON.index(m[4]) + 1, int(m[3]))
        return None, d, m[6].strip(), (int(m[1]), int(m[2]))
    m = OLD.match(line)
    if m:
        return None, dt.date(int(m[1]), int(m[2]), int(m[3])), m[4].strip(), None
    m = MAJOR.match(line)
    if m:
        return int(m[1]), None, m[2].strip(), None
    return None, None, line[3:].strip(), None


def main():
    check = "--check" in sys.argv
    lines = LOG.read_text(encoding="utf-8").split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith("## ")]
    if not idx:
        sys.exit("no release headings in CHANGELOG.md")
    today = sydney_today()
    major, minor, newest = 1, -1, None
    for i in reversed(idx):                       # oldest first
        forced, date, title, had = parse(lines[i])
        if had and had[1] == 0 and had[0] > major:  # a heading already numbered vN.0 starts a new major
            forced = had[0]
        if forced and forced > major:
            major, minor = forced, 0
        else:
            minor += 1
        date = date or today
        ver = f"{major}.{minor}"
        lines[i] = f"## v{ver} ({date.day} {MON[date.month - 1]} {date.year}): {title}"
        newest = ver
    new_log = "\n".join(lines)
    changed = []
    if new_log != LOG.read_text(encoding="utf-8"):
        changed.append("CHANGELOG.md")
        if not check:
            LOG.write_text(new_log, encoding="utf-8")
    for page in PAGES:
        html = page.read_text(encoding="utf-8")
        out = re.sub(r"<!--ver-->.*?<!--/ver-->", f"<!--ver-->{newest}<!--/ver-->", html)
        if out != html:
            changed.append(page.name)
            if not check:
                page.write_text(out, encoding="utf-8")
    print(f"v{newest}" + (f" changed {', '.join(changed)}" if changed else " up to date"))
    if check and changed:
        sys.exit(1)


if __name__ == "__main__":
    main()
