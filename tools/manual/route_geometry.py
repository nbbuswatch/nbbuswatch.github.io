"""Manual study helper (run by hand from the route-geometry workflow, never on a schedule).

Saves the Keolis Region 8 route shapes from the TfNSW timetable and the road features along them
from OpenStreetMap (speed limits, traffic lights, stop / give way signs, roundabouts, traffic calming)
to OUTDIR, for an offline estimate of minimum bus running times. Nothing is committed.

Usage: python route_geometry.py OUTDIR
"""
import csv
import gzip
import io
import json
import os
import sys
import zipfile
from collections import Counter

import requests

API = "https://api.transport.nsw.gov.au/v1/gtfs"
BBOX = "-33.90,151.10,-33.55,151.36"
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
QUERY = f"""[out:json][timeout:600][maxsize:900000000];
(
  way["highway"~"^(motorway|motorway_link|trunk|trunk_link|primary|primary_link|secondary|secondary_link|tertiary|tertiary_link|unclassified|residential|living_street|service|busway|road)$"]({BBOX});
)->.w;
.w out tags geom;
(
  node["highway"~"^(traffic_signals|stop|give_way|mini_roundabout|crossing|speed_camera|bus_stop)$"]({BBOX});
  node["traffic_calming"]({BBOX});
  way["traffic_calming"]({BBOX});
  node["crossing"="traffic_signals"]({BBOX});
);
out tags geom;
"""


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    key = os.environ["TFNSW_API_KEY"].strip()
    r = requests.get(f"{API}/schedule/buses/GSBC008", headers={"Authorization": f"apikey {key}"}, timeout=600)
    r.raise_for_status()
    z = zipfile.ZipFile(io.BytesIO(r.content))
    for name in ("shapes.txt", "trips.txt", "routes.txt", "stops.txt", "stop_times.txt", "calendar.txt", "calendar_dates.txt"):
        if name in z.namelist():
            with gzip.open(os.path.join(out, name + ".gz"), "wb") as f:
                f.write(z.read(name))
    n, blk = Counter(), 0
    with z.open("trips.txt") as f:
        for t in csv.DictReader(io.TextIOWrapper(f, "utf-8-sig")):
            n["trips"] += 1
            if (t.get("block_id") or "").strip():
                n["with_block_id"] += 1
    print("timetable trips / with block_id:", dict(n))
    if os.environ.get("SKIP_OSM"):
        return
    for url in OVERPASS:
        try:
            q = requests.post(url, data={"data": QUERY}, timeout=900,
                              headers={"User-Agent": "nbbuswatch-study/1.0"})
            q.raise_for_status()
            data = q.json()
            with gzip.open(os.path.join(out, "osm.json.gz"), "wt") as f:
                json.dump(data, f)
            c = Counter()
            for e in data.get("elements", []):
                t = e.get("tags", {})
                c[(e["type"], t.get("highway") or ("calming:" + t.get("traffic_calming", "")))] += 1
            print("osm elements:", sum(c.values()))
            break
        except Exception as exc:
            print("overpass failed", url, exc)


if __name__ == "__main__":
    main()
