"""Planned cancellations: trips TfNSW cancelled for a planned reason (special event, road closure,
roadworks), read from the TfNSW realtime alerts feed. These are left out of the headline cancellation
figures, the same as a trip that was taken out of the timetable, and shown separately on the site.

Kept narrow on purpose: an alert only counts as planned if its cause is a special event, construction,
maintenance or holiday, or its text says so (road closure, event, roadworks...), and never if the text
mentions staff, drivers, buses, breakdowns or "operational" reasons. A cancelled trip is tagged if the
alert names that trip, or names its route with a "no service" / "reduced service" effect for a period
that covers the trip's departure.
"""
import datetime as dt
import re
from zoneinfo import ZoneInfo

SYD = ZoneInfo("Australia/Sydney")
ALERTS_URL = "https://api.transport.nsw.gov.au/v2/gtfs/alerts/buses"

PLANNED_CAUSES = {"SPECIAL_EVENT": "Special event", "CONSTRUCTION": "Roadworks",
                  "MAINTENANCE": "Roadworks", "HOLIDAY": "Public holiday"}
ROUTE_EFFECTS = {"NO_SERVICE", "REDUCED_SERVICE", "MODIFIED_SERVICE"}
# Text that marks an alert as planned, with the short reason shown on the site
PLANNED_WORDS = [
    (r"new year'?s eve|\bnye\b|fireworks", "New Year's Eve"),
    (r"special event|\bevent\b|festival|concert|parade|marathon|fun run|carnival|surf (comp|contest|classic)", "Special event"),
    (r"road ?closure|roads? (will be |are )?closed|road closed", "Road closure"),
    (r"road ?works?|construction|resurfacing|maintenance work", "Roadworks"),
]
# Anything like this is the operator's own problem, never planned
UNPLANNED_WORDS = re.compile(r"operational|driver|staff|crew|fleet|industrial|strike|mechanical|breakdown|"
                             r"vehicle (issue|fault|availability)|resourc|unavailab|shortage", re.I)


def _enum_name(enum, value):
    try:
        return enum.Name(value)
    except Exception:
        return ""


def _text(ts):
    for t in getattr(ts, "translation", []):
        if t.text and (not t.language or t.language.lower().startswith("en")):
            return t.text.strip()
    return ""


def classify(cause, header, desc):
    """Return the short planned reason, or "" if the alert isn't a planned one."""
    text = f"{header} {desc}"
    if UNPLANNED_WORDS.search(text):
        return ""
    for pat, reason in PLANNED_WORDS:
        if re.search(pat, text, re.I):
            return reason
    return PLANNED_CAUSES.get(cause, "")


def parse_alerts(feed, alert_cls):
    """FeedMessage -> list of alerts (dicts): planned ones (reason set), plus unplanned ones that name
    trips (reason ""), so a trip TfNSW says was cancelled for an operational reason is never tagged
    planned just because a road closure was on at the time. alert_cls is gtfs_realtime_pb2.Alert."""
    out = []
    for e in feed.entity:
        if not e.HasField("alert"):
            continue
        a = e.alert
        cause = _enum_name(alert_cls.Cause, a.cause)
        effect = _enum_name(alert_cls.Effect, a.effect)
        header, desc = _text(a.header_text), _text(a.description_text)
        reason = classify(cause, header, desc)
        routes, trips = set(), set()
        for ie in a.informed_entity:
            if ie.HasField("trip") and ie.trip.trip_id:
                trips.add(ie.trip.trip_id)
            elif ie.route_id:
                routes.add(ie.route_id)
        if not routes and not trips:
            continue   # stop-only alerts (a stop moved or closed) don't cancel trips
        if not reason:
            if not trips:
                continue
            routes = set()   # unplanned alerts are kept only to know which named trips are NOT planned
        periods = [(p.start or 0, p.end or 0) for p in a.active_period] or [(0, 0)]
        out.append({"id": e.id, "cause": cause, "effect": effect, "reason": reason, "header": header[:200],
                    "routes": sorted(routes), "trips": sorted(trips), "periods": periods})
    return out


def trip_epoch(service_date, start_time):
    """'2026-12-31', '25:10' -> unix seconds (times past midnight roll into the next day)."""
    try:
        h, m = (int(x) for x in start_time.split(":")[:2])
        d = dt.date.fromisoformat(service_date) + dt.timedelta(days=h // 24)
        return int(dt.datetime(d.year, d.month, d.day, h % 24, m, tzinfo=SYD).timestamp())
    except Exception:
        return None


def in_period(t, periods):
    return any((not s or t >= s) and (not e or t <= e) for s, e in periods)


def match(row, route_id, alerts):
    """Planned reason for one cancelled trip (a cancellations.csv row), or ""."""
    t = trip_epoch(row["service_date"], row.get("start_time") or "")
    named = [a["reason"] for a in alerts if row["trip_id"] in a["trips"]]
    if named:
        return "" if "" in named else named[0]
    if t is None or not route_id:
        return ""
    for a in alerts:
        if a["reason"] and route_id in a["routes"] and a["effect"] in ROUTE_EFFECTS and in_period(t, a["periods"]):
            return a["reason"]
    return ""


def tag_rows(rows, trip_route, alerts, since):
    """Tag cancellations (service_date >= since) that a planned alert covers. Once tagged, a row stays
    tagged (the alert disappears once it's over). Returns True if anything changed."""
    changed = False
    for r in rows:
        if r.get("planned") or r.get("reinstated") or r["service_date"] < since:
            continue
        reason = match(r, trip_route(r["trip_id"]), alerts)
        if reason:
            r["planned"] = reason
            changed = True
    return changed
