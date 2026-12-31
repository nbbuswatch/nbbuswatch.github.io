"""Keep every post caption to at most 400 characters (12 Dec 2026, Trappy's rule).

fit(text) trims a finished caption step by step until it fits, dropping the least useful lines first.
Never dropped: the opening (hook) line, the 🚧 planned-trips note, the 💬 question, the 👉 link, the 👍 follow line and the 🧾 Ref line.
Length is counted in UTF-16 units, the way Facebook and Instagram count, so emoji count as 2.
"""

CAP = 400

KEEP = ("💬", "👉", "👍", "🧾", "🚍", "🚧", "🔔", "📤", "🚌", "🎙️")   # 🚌 = the headline figure line   # 🔔 = free alerts line (27 Dec 2026)   # 🚧 = planned trips not counted (fairness note)
DROP_FIRST = ("ℹ️", "📲", "🗓️", "Worked out from", "Routes counted", "Every dot is a bus")
DROP_LATER = ("📅",)


def clen(s):
    return len(s.encode("utf-16-le")) // 2


def _squash(lines):
    out = []
    for ln in lines:
        if ln.strip() == "" and (not out or out[-1].strip() == ""):
            continue
        out.append(ln)
    while out and out[-1].strip() == "":
        out.pop()
    return out


def _join(lines):
    return "\n".join(_squash(lines))


def fit(text, cap=CAP, mood=(), short_follow="👍 Follow for tomorrow's numbers 🚌"):
    """Trim text to cap characters. mood: lines that are flavour only (dropped early).
    short_follow: what a long 👍 follow line shrinks to (group posts name their next day, 25 Dec 2026)."""
    if clen(text) <= cap:
        return text
    lines = text.split("\n")
    first = next((i for i, ln in enumerate(lines) if ln.strip()), 0)

    def protected(i, ln):
        return i == first or ln.startswith(KEEP) or ln.startswith("✅ A quiet one")

    def tags(keep):
        for i, ln in enumerate(lines):
            if ln.startswith("#"):
                lines[i] = " ".join(ln.split()[:keep])

    def shorten_tail():
        for i, ln in enumerate(lines):
            if ln.startswith("👉") and "http" in ln:
                lines[i] = "👉 " + ln[ln.index("http"):].rstrip("/")
            elif ln.startswith("👍"):
                lines[i] = short_follow

    def drop(test):
        for i in range(len(lines) - 1, -1, -1):
            ln = lines[i]
            if ln.strip() and not protected(i, ln) and test(ln):
                del lines[i]
                if clen(_join(lines)) <= cap:
                    return True
        return False

    steps = [
        lambda: tags(3),
        shorten_tail,
        lambda: drop(lambda ln: ln.startswith(DROP_FIRST)),
        lambda: drop(lambda ln: ln in mood or "Weather" in ln),
        lambda: drop(lambda ln: ln.startswith(DROP_LATER)),
        lambda: drop(lambda ln: not ln.startswith("#")),   # 27 Dec 2026: 3 local hashtags always stay
    ]
    for step in steps:
        step()
        if clen(_join(lines)) <= cap:
            return _join(lines)
    # last resort: cut the longest unprotected-or-not line, keeping the 🧾 Ref line whole
    out = _squash(lines)
    while clen("\n".join(out)) > cap:
        i = max((i for i, ln in enumerate(out) if not ln.startswith(("🧾", "#"))), key=lambda i: clen(out[i]))
        over = clen("\n".join(out)) - cap
        keep = max(0, len(out[i]) - over - 2)
        out[i] = out[i][:keep].rstrip() + "…" if keep else ""
        out = _squash(out)
    return "\n".join(out)
