"""Manual study helper (run by hand from the timetable-history workflow, never on a schedule).
Downloads archived copies (Internet Archive) of published Northern Beaches route timetable PDFs, one copy of each
timetable version, and compares the TfNSW schedule API with and without a date. Writes files only."""
import os, sys, json, re, time, zipfile, io, requests
out = sys.argv[1]; os.makedirs(out + '/pdf', exist_ok=True)
log = open(os.path.join(out, 'log.txt'), 'w')
def p(*a): print(*a); print(*a, file=log); log.flush()
H = {'Authorization': 'apikey ' + os.environ.get('TFNSW_API_KEY', ''), 'User-Agent': 'nbbuswatch-study'}
for q in ['', '?date=20220101', '?date=2022-01-01', '?version=20220101']:
    try:
        r = requests.get('https://api.transport.nsw.gov.au/v1/gtfs/schedule/buses/GSBC008' + q, headers=H, timeout=180)
        z = zipfile.ZipFile(io.BytesIO(r.content)); cal = z.read('calendar.txt').decode()[:400] if 'calendar.txt' in z.namelist() else ''
        fi = z.read('feed_info.txt').decode()[:300] if 'feed_info.txt' in z.namelist() else ''
        p('SCHED', q, r.status_code, len(r.content), z.namelist(), '|', cal.replace('\n', ' / '), '|', fi.replace('\n', ' / '))
    except Exception as e: p('SCHED', q, 'ERR', e)
R8 = set('B1 BN1 100 111 114 115 119 120 122 135 136 137 139 140 142 143 144 145 146 150X 151 154X 155 156 158 159 160X 161 162 165X 166 167 168X 169 170X 171X 172X 173X 174X 175 176X 177 177X 178 179 180 180X 181X 182 183 184 185 186 187 188 190X 191 192 193 196 197 199 201 225 227 228 229 230 238 243 246 249 263 280 L60 L78 L88 L90 E50 E54 E65 E66 E68 E69 E70 E75 E76 E77 E78 E79 E80 E83 E84 E85 E86 E87 E88 E89 L85'.split())
seen = {}
for pref in ['transportnsw.info/documents/timetables/', 'www.transportnsw.info/documents/timetables/']:
    r = requests.get('https://web.archive.org/cdx/search/cdx', params={'url': pref, 'matchType': 'prefix', 'output': 'json', 'fl': 'original,timestamp,mimetype,statuscode',
                     'filter': 'statuscode:200', 'from': '2019', 'limit': '200000'}, timeout=300)
    for o, ts, mt, sc in (r.json()[1:] if r.ok else []):
        f = o.split('?')[0].split('/')[-1]
        m = re.match(r'(17|29|36)-([A-Z]*\d+[A-Z]?)-.*\.pdf$', f, re.I)
        if m and m.group(2).upper() in R8 and f not in seen: seen[f] = (ts, o)
p('PDF versions', len(seen))
ok = 0
T_END = time.time() + 290 * 60  # stop in time to hand over what we have
for f, (ts, o) in sorted(seen.items()):
    if time.time() > T_END: p('deadline reached, stopping'); break
    for k in range(3):
        try:
            r = requests.get(f'https://web.archive.org/web/{ts}id_/{o}', timeout=120)
            if r.ok and r.content[:4] == b'%PDF': open(f'{out}/pdf/{f}', 'wb').write(r.content); ok += 1; break
            p('BAD', f, r.status_code); time.sleep(5)
        except Exception as e: p('ERR', f, e); time.sleep(10)
    time.sleep(1.0)
p('downloaded', ok)
