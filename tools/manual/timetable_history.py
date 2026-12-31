"""Manual study helper (run by hand from the timetable-history workflow, never on a schedule).
Looks for older published Northern Beaches bus timetables: probes the TfNSW historical GTFS service with the
project's API key and lists archived copies of route timetables in the Internet Archive. Writes logs only."""
import os, sys, json, re, requests
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, 'log.txt'), 'w')
def p(*a): print(*a); print(*a, file=log); log.flush()
key = os.environ.get('TFNSW_API_KEY', '')
H = {'Authorization': 'apikey ' + key, 'User-Agent': 'nbbuswatch-study'}
for u in ['https://api.transport.nsw.gov.au/v1/gtfs/historical', 'https://api.transport.nsw.gov.au/v1/gtfs/historical/schedule',
          'https://api.transport.nsw.gov.au/v1/gtfs/historical/buses', 'https://api.transport.nsw.gov.au/v1/historical/gtfs',
          'https://api.transport.nsw.gov.au/v2/gtfs/historical', 'https://api.transport.nsw.gov.au/v1/gtfs/schedule/buses/GSBC008?date=20220101']:
    try:
        r = requests.get(u, headers=H, timeout=60, stream=True); body = r.raw.read(600, decode_content=True)
        p('API', u, r.status_code, r.headers.get('content-type'), body[:400])
    except Exception as e: p('API', u, 'ERR', e)
R8 = ['B1', 'BN1', '100', '111', '114', '115', '119', '120', '122', '135', '136', '137', '139', '140', '142', '143', '144', '145', '146', '150X',
      '151', '154X', '155', '156', '158', '159', '160X', '161', '162', '165X', '166', '167', '168X', '169', '170X', '171X', '172X', '173X', '174X',
      '175', '176X', '177', '177X', '178', '179', '180', '180X', '181X', '182', '183', '184', '185', '186', '187', '188', '190X', '191', '192', '193',
      '196', '197', '199', '201', '225', '227', '228', '229', '230', '238', '243', '246', '249', '263', '280']
res = {}
for pref in ['transportnsw.info/documents/timetables/', 'transportnsw.info/routes/details/sydney-buses/', 'transportnsw.info/routes/details/sydney-buses-network/',
             'transportnsw.info/routes/bus/', 'www.transportnsw.info/documents/timetables/']:
    try:
        r = requests.get('https://web.archive.org/cdx/search/cdx', params={'url': pref, 'matchType': 'prefix', 'output': 'json', 'fl': 'original,timestamp,mimetype,statuscode',
                         'filter': 'statuscode:200', 'from': '2019', 'limit': '200000'}, timeout=300)
        rows = r.json()[1:] if r.ok and r.text.strip() else []
        p('CDX', pref, r.status_code, len(rows))
        res[pref] = rows
    except Exception as e: p('CDX', pref, 'ERR', e)
json.dump(res, open(os.path.join(out, 'cdx.json'), 'w'))
# summarise snapshots per Region 8 route
pat = re.compile(r'(?<![0-9A-Za-z])(' + '|'.join(sorted(R8, key=len, reverse=True)) + r')(?![0-9A-Za-z])', re.I)
summ = {}
for pref, rows in res.items():
    for o, ts, mt, sc in rows:
        tail = o.split(pref.split('/')[-2] + '/', 1)[-1] if '/' in pref else o
        m = pat.search(tail)
        if m: summ.setdefault(m.group(1).upper(), set()).add((ts[:8], o))
p('ROUTES WITH SNAPSHOTS', len(summ))
for k in sorted(summ): 
    ds = sorted({d for d, _ in summ[k]}); p(k, len(summ[k]), ds[0] if ds else '', ds[-1] if ds else '', 'years', sorted({d[:4] for d in ds}))
json.dump({k: sorted(v) for k, v in summ.items()}, open(os.path.join(out, 'snapshots.json'), 'w'))
for u in ['https://transitfeeds.com/p/transport-for-nsw/237', 'https://transitfeeds.com/p/transport-for-nsw']:
    try: r = requests.get(u, timeout=60); p('TF', u, r.status_code, re.findall(r'(\d{1,2} \w+ 20\d\d)', r.text)[:20])
    except Exception as e: p('TF', u, 'ERR', e)
