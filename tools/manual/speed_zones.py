"""Manual study helper (run by hand from the speed-zones workflow, never on a schedule).

Downloads the official NSW speed zone and school zone layers (open data) and OpenStreetMap
schools, cuts them to the Northern Beaches / lower north shore box and writes GeoJSON to OUTDIR,
for an offline check of bus running times against posted limits. Nothing is committed.

Usage: python speed_zones.py OUTDIR
"""
import gzip
import io
import json
import os
import sys
import zipfile

import requests

BOX = (151.10, -33.90, 151.36, -33.55)  # lon/lat west, south, east, north
CKAN = [
    ("https://data.nsw.gov.au/data/api/3/action/package_show", "nsw-2-speed-zones", {}),
    ("https://data.nsw.gov.au/data/api/3/action/package_search", "speed zones", {}),
    ("https://opendata.transport.nsw.gov.au/data/api/3/action/package_show", "speed-zones", "key"),
]
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
SCHOOLS = f"""[out:json][timeout:300];
(nwr["amenity"~"^(school|kindergarten)$"]({BOX[1]},{BOX[0]},{BOX[3]},{BOX[2]}););
out tags center;"""
log = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    log.append(s)


def resources():
    key = os.environ.get("TFNSW_API_KEY", "")
    found = []
    for url, ident, hdr in CKAN:
        h = {"Authorization": f"apikey {key}"} if hdr == "key" and key else {}
        params = {"id": ident} if url.endswith("package_show") else {"q": ident, "rows": 20}
        try:
            r = requests.get(url, params=params, headers=h, timeout=60)
            say("ckan", url, ident, r.status_code)
            res = r.json()["result"]
            pkgs = res["results"] if "results" in res else [res]
            for p in pkgs:
                say("  package", p.get("name"), p.get("title"), p.get("metadata_modified"))
                for x in p.get("resources", []):
                    say("    res", x.get("name"), x.get("format"), x.get("url"), x.get("last_modified"))
                    found.append((x.get("name") or "", x.get("format") or "", x.get("url") or "", h))
        except Exception as exc:  # keep going, the log says what failed
            say("  failed", exc)
    return found


def cut(raw, name, out):
    import geopandas as gpd
    path = os.path.join(out, "raw_" + name)
    with open(path, "wb") as f:
        f.write(raw)
    layers = []
    try:
        if zipfile.is_zipfile(path):
            z = zipfile.ZipFile(path)
            say("    zip members", [m for m in z.namelist()][:30])
            for m in z.namelist():
                if m.lower().endswith((".shp", ".geojson", ".json", ".gpkg", ".gdb/")) or m.lower().endswith(".gdb"):
                    layers.append(f"zip://{path}!{m}")
            if not layers:
                layers.append(f"zip://{path}")
        else:
            layers.append(path)
    except Exception as exc:
        say("    zip read failed", exc)
    n = 0
    for lay in layers:
        try:
            g = gpd.read_file(lay)
            say("    layer", lay, len(g), "rows", g.crs, list(g.columns)[:25])
            if g.crs is not None:
                g = g.to_crs(4326)
            g = g.cx[BOX[0]:BOX[2], BOX[1]:BOX[3]]
            dest = os.path.join(out, f"{os.path.splitext(name)[0]}_{n}.geojson.gz")
            with gzip.open(dest, "wt") as f:
                f.write(g.to_json())
            say("    kept", len(g), "rows ->", os.path.basename(dest))
            n += 1
        except Exception as exc:
            say("    layer failed", lay, exc)
    os.remove(path)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    seen = set()
    for name, fmt, url, h in resources():
        low = (name + " " + url).lower()
        if not url or url in seen or not any(k in low for k in ("speed", "school", "zone")):
            continue
        if fmt.lower() in ("pdf", "html", "api") or url.lower().endswith(".pdf"):
            continue
        seen.add(url)
        try:
            r = requests.get(url, headers=h, timeout=600)
            say("  get", url, r.status_code, len(r.content), r.headers.get("content-type"))
            if r.status_code == 200 and len(r.content) > 1000 and b"<html" not in r.content[:500].lower():
                fname = "".join(c if c.isalnum() or c in "._-" else "_" for c in (name or "layer"))[:60]
                ext = os.path.splitext(url.split("?")[0])[1] or ".zip"
                cut(r.content, fname + ext, out)
        except Exception as exc:
            say("  get failed", url, exc)
    for url in OVERPASS:
        try:
            r = requests.post(url, data={"data": SCHOOLS}, timeout=400)
            r.raise_for_status()
            with gzip.open(os.path.join(out, "osm_schools.json.gz"), "wt") as f:
                f.write(r.text)
            say("schools", len(r.json().get("elements", [])))
            break
        except Exception as exc:
            say("overpass failed", url, exc)
    with open(os.path.join(out, "log.txt"), "w") as f:
        f.write("\n".join(log))


if __name__ == "__main__":
    main()
