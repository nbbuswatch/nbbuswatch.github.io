"""Puts the Christmas or the normal app icons in place for today's Sydney date (24 Dec 2026, owner asked).

Christmas icons (icons/xmas/) from 24 to 26 Dec, normal ones (icons/normal/) any other day. The manifest,
favicon and apple-touch-icon keep pointing at icons/icon-*.png, so this copies the right set over them.
Run by .github/workflows/xmas.yml just after midnight Sydney time on those days. Prints "changed" if it
copied anything. Use --force xmas|normal to pick a set by hand.
"""
import datetime, filecmp, shutil, sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2] / "icons"
FILES = ["icon-192.png", "icon-512.png", "maskable-512.png", "apple-touch-icon.png"]


def main():
    if "--force" in sys.argv:
        want = sys.argv[sys.argv.index("--force") + 1]
    else:
        now = datetime.datetime.now(ZoneInfo("Australia/Sydney"))
        want = "xmas" if now.month == 12 and 24 <= now.day <= 26 else "normal"
    changed = False
    for f in FILES:
        src, dst = ROOT / want / f, ROOT / f
        if not dst.exists() or not filecmp.cmp(src, dst, shallow=False):
            shutil.copyfile(src, dst)
            changed = True
    print(want, "changed" if changed else "unchanged")


if __name__ == "__main__":
    main()
