"""Every figure on the dashboard: where it comes from and how it is read.
Each reader returns (names, {period: [values]}) and files a value under the period it DESCRIBES,
never under the day it was published. Periods: 2025, 2026-11, 2026-Q3, 2026-12-31."""
import csv, datetime as dt, html, io, json, re, time, urllib.error, urllib.parse, urllib.request

UA = {'User-Agent': 'cyprus-dashboard/1.0', 'Accept': '*/*'}
CY = 'https://cystatdb.cystat.gov.cy/api/v1/en/8.CYSTAT-DB/'
MON = {m: i + 1 for i, m in enumerate('January February March April May June July August September October November December'.split())}
TRM = {m: i + 1 for i, m in enumerate('OCAK ŞUBAT MART NİSAN MAYIS HAZİRAN TEMMUZ AĞUSTOS EYLÜL EKİM KASIM ARALIK'.split())}
EU = 'EU27_2020 AT BE BG CY CZ DE DK EE EL ES FI FR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK'.split()
_last = {}

def get(url, data=None, timeout=40, tries=3, check=None):
    host = urllib.parse.urlsplit(url).netloc
    for n in range(tries):
        gap = 3.2 if 'cystatdb' in host else .3
        wait = _last.get(host, 0) + gap - time.time()
        if wait > 0: time.sleep(wait)
        _last[host] = time.time()
        try:
            h = dict(UA, **({'Content-Type': 'application/json'} if data else {}))
            r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=h)
            with urllib.request.urlopen(r, timeout=timeout) as f: body = f.read()
            if not body.strip(): raise ValueError('empty reply')
            if check: check(body.decode('utf-8-sig', 'replace'))  # a broken reply is asked for again
            return body
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404) or n == tries - 1: raise
        except Exception:
            if n == tries - 1: raise
        time.sleep(6 * (n + 1))

def text(url, **k): return get(url, **k).decode('utf-8-sig', 'replace')
def js(url, **k): return json.loads(text(url, check=json.loads, **k))
def num(s): return float(str(s).replace(',', '').strip())
def per(s):
    s = str(s).strip()
    m = re.fullmatch(r'(\d{4})M(\d\d?)', s)
    if m: return f'{m[1]}-{int(m[2]):02d}'
    m = re.fullmatch(r'(\d{4})Q(\d)', s)
    if m: return f'{m[1]}-Q{m[2]}'
    m = re.fullmatch(r'(\d{4})/(?:\d\d)?(\d\d)', s)  # school year
    return f'{m[1]}/{m[2]}' if m else s

def table(d, tdim, ndim, labels=True):
    """json-stat2 -> (names, {period: [..]}); every other dimension must have one value only."""
    ids, size = d['id'], d['size']
    for i, n in zip(ids, size):
        if i not in (tdim, ndim) and n != 1: raise ValueError(f'{i} has {n} values, expected 1')
    step, s = {}, 1
    for i, n in zip(reversed(ids), reversed(size)): step[i], s = s, s * n
    v = d['value']; at = (lambda k: v.get(str(k))) if isinstance(v, dict) else (lambda k: v[k])
    def cat(dim):
        c = d['dimension'][dim]['category']; ix = c.get('index')
        codes = ix if isinstance(ix, list) else sorted(ix, key=ix.get)
        return codes, c.get('label', {})
    tc, tl = cat(tdim); nc, nl = cat(ndim) if ndim else ([None], {})
    pts = {}
    for a, t in enumerate(tc):
        row = [at(a * step[tdim] + (b * step[ndim] if ndim else 0)) for b in range(len(nc))]
        if any(x is not None for x in row): pts[per(tl.get(t, t))] = row
    return [nl.get(c, c) if labels else c for c in nc] if ndim else [''], pts

def cystat(path, tdim, ndim=None, pick=None, since=None, **fixed):
    """fixed/pick choose by the LABEL text, so a re-numbered table fails instead of giving a wrong figure."""
    url = CY + urllib.parse.quote(path); m = js(url); q = []
    fixed = {k.replace('_', ' '): v for k, v in fixed.items()}; used = set()
    for v in m['variables']:
        c, vals, tx = v['code'], v['values'], [t.strip() for t in v['valueTexts']]
        if c == tdim: s = [a for a, t in zip(vals, tx) if not since or per(t) >= since]
        elif c == ndim:
            if pick is None: s = vals
            else:
                miss = [p for p in pick if p not in tx]
                if miss: raise ValueError(f'label not found: {miss}')
                s = [vals[tx.index(p)] for p in pick]
        else:
            key = next((k for k in fixed if c.upper().startswith(k.upper())), None)
            if key is None: raise ValueError(f'unexpected column {c}')
            used.add(key); w = [a for a, t in zip(vals, tx) if t == fixed[key]]
            if len(w) != 1: raise ValueError(f'{c}: "{fixed[key]}" found {len(w)} times')
            s = w
        q.append({'code': c, 'selection': {'filter': 'item', 'values': s}})
    if used != set(fixed): raise ValueError(f'column missing: {set(fixed) - used}')
    d = js(url, data={'query': q, 'response': {'format': 'json-stat2'}})
    names, pts = table(d, tdim, ndim)
    if pick:  # the server may reorder
        o = [[n.strip() for n in names].index(p) for p in pick]; names = list(pick); pts = {k: [r[i] for i in o] for k, r in pts.items()}
    return names, pts

def eurostat(code, q, ndim=None, pick=None, geo=('CY',), since='2000', names=None):
    g = '&'.join('geo=' + x for x in geo) or 'lang=en'
    more = '&'.join(f'{ndim}={p}' for p in pick) if ndim and pick and ndim != 'geo' else ''
    d = js(f'https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{code}?{g}&sinceTimePeriod={since}&{q}&{more}'.rstrip('&'))
    if len(geo) > 1: ndim = 'geo'
    n, pts = table(d, 'time', ndim, labels=False)
    want = list(pick or (geo if len(geo) > 1 else n))
    if ndim: pts = {k: [r[n.index(w)] if w in n else None for w in want] for k, r in pts.items()}
    return names or want, {k: v for k, v in pts.items() if any(x is not None for x in v)}

def eu(code, q, since): return eurostat(code, q, geo=EU, since=since)
def ecb(key, since='2003'):
    rows = csv.DictReader(io.StringIO(text(f'https://data-api.ecb.europa.eu/service/data/{key}?startPeriod={since}&format=csvdata')))
    return [''], {r['TIME_PERIOD']: [float(r['OBS_VALUE'])] for r in rows if r['OBS_VALUE'] not in ('', 'NaN')}
def worldbank(code):
    j = js(f'https://api.worldbank.org/v2/country/CY/indicator/{code}?format=json&per_page=100')
    return [''], {r['date']: [r['value']] for r in j[1] if r['value'] is not None and r['date'] >= '1995'}
def imf(codes, names):
    out = {}
    for i, c in enumerate(codes):
        for y, v in js(f'https://www.imf.org/external/datamapper/api/v1/{c}/CYP')['values'][c]['CYP'].items():
            if y >= '1995': out.setdefault(y, [None] * len(codes))[i] = v
    return names, out
def owid(slug, since='1990'):
    rows = [r for r in csv.DictReader(io.StringIO(text(f'https://ourworldindata.org/grapher/{slug}.csv?csvType=full'))) if r['Code'] == 'CYP' and r['Year'] >= since]
    k = [c for c in rows[0] if c not in ('Entity', 'Code', 'Year', 'Day')][0]
    return [''], {r['Year']: [float(r[k])] for r in rows if r[k]}

def links(url, pat):
    out = []
    for h in re.findall(r'href="([^"]+)"', text(url)):
        h = html.unescape(h)
        if re.search(pat, urllib.parse.unquote(h), re.I):
            h = urllib.parse.urljoin(url, h)
            if h not in out: out.append(h)
    if not out: raise ValueError(f'no link like {pat} on {url}')
    return out
def quote(u):
    p = urllib.parse.urlsplit(u); return urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(urllib.parse.unquote(p.path)), p.query, ''))
def pdf(url):
    import pypdf
    return [p.extract_text() for p in pypdf.PdfReader(io.BytesIO(get(quote(url), timeout=90))).pages]

# ---- Cyprus files and pages
_dams = {}
def dams_raw():
    if not _dams: _dams.update(js('https://dams.wdd.moa.gov.cy/api/data'))
    return _dams
def by_month(at, val):
    """Readings are dated the 1st and the 15th; one taken on the 1st shows the end of the month before."""
    v = {k: val(r) for k, r in at.items()}; v = {k: x for k, x in v.items() if x is not None}
    out = {k[:7]: x for k, x in sorted(v.items()) if k[8:] != '01'}  # the 15th, only where the 1st is missing
    for k, x in v.items():
        if k[8:] == '01': out[str(dt.date.fromisoformat(k) - dt.timedelta(days=1))[:7]] = x
    return out
def dams_history():
    """End-of-month level since 1988, one dam at a time: ({day: {dam: volume}}, {dam: capacity})"""
    if 'old' not in _dams:
        cap = {x['name']: x['capacity'] for x in dams_raw()['dams']}; at = {}
        for n in cap:
            for r in js('https://dams.wdd.moa.gov.cy/api/historical/storage?dam=' + urllib.parse.quote(n)).get(n, []):
                if r['value'] is not None: at.setdefault(r['date'], {})[n] = r['value']
        _dams['old'] = at, cap
    return _dams['old']
def dams_each():
    """Each dam, % full at the end of each month"""
    import collect
    d = dams_raw(); cap = {x['name']: x['capacity'] for x in d['dams']}; big = sorted(cap, key=lambda n: -cap[n]); row = lambda r: [round(r[n] / cap[n] * 100, 1) if n in r else None for n in big]
    out = {} if (collect.DATA / 'dams_each.json').exists() else by_month(dams_history()[0], row)
    for k, r in d['daily'].items():
        last = {n: v[max(v, key=int)] for n, v in r.items() if v}
        if len(last) >= .9 * len(cap): out[k] = row(last)
    return big, out
def dams_month():
    """Last dated reading of each month. The feed's own 'monthly' list is not used: it holds the reading at the START of a month."""
    import collect
    d = dams_raw(); cap = {x['name']: x['capacity'] for x in d['dams']}; tot = sum(cap.values())
    whole = lambda r: [round(sum(r.values()) / sum(cap[n] for n in r) * 100, 1)] if sum(cap[n] for n in r) >= .5 * tot else None
    out = {} if (collect.DATA / 'dams.json').exists() else by_month(dams_history()[0], whole)  # the years since 1988 are read once
    for k, r in d['daily'].items():
        last = {n: v[max(v, key=int)] for n, v in r.items() if v}
        if len(last) >= .9 * len(cap): out[k] = [round(sum(last.values()) / tot * 100, 1)]
    return [''], out, {'note': 'Since 14 December 2026 the department counts 21 dams, not 18. Past months count the three new ones (Solea, Tamasou, Klirou) where it has readings for them: that adds up to about 1 point to its older totals for 2014 to 2020.'}
def dams_now():
    d = js('https://dams.wdd.moa.gov.cy/api/latest'); day = max(int(x) for r in d['daily'].values() for x in r)
    st = d['storage']; big = sorted(d['dams'], key=lambda x: -x['capacity'])
    if len(st) < .9 * len(big): raise ValueError('dams missing')
    tot = sum(x['capacity'] for x in big)
    return ['All dams'] + [x['name'] for x in big], {f"{d['monthKey']}-{day:02d}": [round(sum(st.values()) / tot * 100, 1)] + [round(st[x['name']] / x['capacity'] * 100, 1) if x['name'] in st else None for x in big]}
def dams_size():
    big = sorted(dams_raw()['dams'], key=lambda x: -x['capacity'])
    return [x['name'] for x in big], {str(dt.date.today().year): [x['capacity'] for x in big]}
def weather():
    import xml.etree.ElementTree as E
    want = {'ATHALASSA': 'Nicosia', 'LIMASSOL': 'Limassol', 'LCLK': 'Larnaca', 'PAPHOS': 'Paphos', 'TROODOS': 'Troodos', 'POLIS': 'Polis', 'CAVO_GRECO': 'Cape Greco', 'KPYRGOS': 'Kato Pyrgos'}
    got = {}
    for o in E.fromstring(get('https://www.dom.org.cy/AWS/OpenData/CyDoM.xml')).findall('observations'):
        n = o.findtext('station_code'); v = {x.findtext('observation_name'): x.findtext('observation_value') for x in o.findall('observation')}
        if n in want:
            try: got[want[n]] = (o.findtext('date_time')[:16], float(v['Air Temperature (1.2m)']))
            except (KeyError, TypeError, ValueError): pass
    top = max(t for t, _ in got.values()); got = {k: v for k, v in got.items() if v[0][:13] == top[:13]}  # drop stations that stopped reporting
    if len(got) < 4: raise ValueError(f'only {len(got)} stations')
    names = [n for n in want.values() if n in got]
    return names, {top[:10]: [got[n][1] for n in names]}, {'time': top[11:]}
def air():
    got = {}
    for s in js('https://www.airquality.dli.mlsi.gov.cy/all_stations_data_PM')['data'].values():
        for k, p in s['pollutants'].items():
            if k != 'date_time' and p['notation'].translate(str.maketrans('₂₅', '25')) == 'PM2.5':
                try: got[re.sub(r' (Station|- (Traffic|Industrial|Background).*)', '', s['name_en']).strip()] = (s['pollutants']['date_time'][:16], round(float(p['value']), 1))
                except (TypeError, ValueError): pass
    top = max(t for t, _ in got.values()); names = [n for n in got if got[n][0][:10] == top[:10]]
    if len(names) < 4: raise ValueError(f'only {len(names)} stations')
    return names, {top[:10]: [got[n][1] for n in names]}, {'time': top[11:]}
def sea():
    names, row, day = [], [], ''
    for n, a, o in (('Limassol', 34.65, 33.05), ('Larnaca', 34.88, 33.68), ('Paphos', 34.74, 32.38), ('Ayia Napa', 34.96, 34.02)):
        j = js(f'https://marine-api.open-meteo.com/v1/marine?latitude={a}&longitude={o}&current=sea_surface_temperature')['current']
        if j['sea_surface_temperature'] is not None: names.append(n); row.append(j['sea_surface_temperature']); day = j['time'][:10]
    return names, {day: row}
TOWN = {'Nicosia': (35.15, 33.35), 'Limassol': (34.69, 33.04), 'Larnaca': (34.92, 33.62), 'Paphos': (34.77, 32.43), 'Troodos': (34.92, 32.88)}
COAST = {'Limassol': (34.625, 33.125), 'Larnaca': (34.875, 33.725), 'Paphos': (34.675, 32.375), 'Ayia Napa': (34.925, 34.025)}  # centres of the satellite's 5 km squares, just off the coast
_om = {}
def openmeteo(i, first, base, var, places, how, hourly=False):
    """Monthly figures from daily or hourly model values. All years on the first run, then only the last months. The running month is a figure 'so far'."""
    import collect
    end = dt.date.today() - dt.timedelta(days=1); f = collect.DATA / f'{i}.json'; a = dt.date(first, 1, 1)
    if f.exists(): a = (end.replace(day=1) - dt.timedelta(days=40)).replace(day=1)
    lat, lon = (','.join(str(p[k]) for p in places.values()) for k in (0, 1)); got = {}
    while a <= end:
        b = min(dt.date(a.year, 12, 31), end); u = f'{base}?latitude={lat}&longitude={lon}&start_date={a}&end_date={b}&{"hourly" if hourly else "daily"}={var[0]}&timezone=Asia%2FNicosia'
        if u not in _om:
            _om[u] = js(u, timeout=90)
            if (b - a).days > 100: time.sleep(14)  # the free service counts long requests as many
        for k, j in enumerate(_om[u]):
            q = j['hourly' if hourly else 'daily']
            for t, v in zip(q['time'], q[var[1]]):
                if v is not None: got.setdefault(t[:7], [[] for _ in places])[k].append(v)
        a = dt.date(a.year + 1, 1, 1)
    out = {}
    for m, r in sorted(got.items()):
        need = 1 if m == f'{end:%Y-%m}' else 25 * (24 if hourly else 1)  # a month with many days missing is left out
        row = [round(how(x), 1) if len(x) >= need else None for x in r]
        if any(x is not None for x in row): out[m] = row
    return list(places), out
mean = lambda x: sum(x) / len(x)
def clean_score():
    n, p = owid('ti-corruption-perception-index'); p.setdefault('2025', [55])  # published 10 February 2026, https://www.transparency.org/en/countries/cyprus ; not yet at Our World in Data
    return n, p
STATION = {'Nicosia': ['Αθαλάσσα'], 'Limassol': ['Λεμεσός (Δημ. Κήπος)', 'Λεμεσός Νέο Λιμάνι'], 'Larnaca': ['Λάρνακα Αεροδρόμιο'], 'Paphos': ['Πάφος Αεροδρόμιο'], 'Troodos': ['Πρόδρομος Δασ. Κολ.']}
_met = []
def met_rows():
    """Daily highs, lows and rain measured at the official stations since 2010: one file, a new edition each spring"""
    if not _met:
        base = 'https://www.data.gov.cy'; page = text(base + '/index.php/el/dataset/megisti-elahisti-thermokrasia-kai-brohoptosi-se-imerisia-basi')
        u = re.findall(r'href="([^"]*\.csv)"', page)
        if len(set(u)) != 1: raise ValueError(f'{len(set(u))} files on the page, one expected')
        _met.extend(csv.reader(text(urllib.parse.urljoin(base, u[0])).lstrip('\ufeff').splitlines()))
    return _met
def met_num(x):
    x = re.sub(r'\.\.+', '.', x.strip()).lower()
    return 0.0 if x == 'tr' else float(x) if re.fullmatch(r'-?\d+(\.\d+)?', x) else None  # tr = a trace of rain; : and . and NR = no reading
def measured(col, how, need):
    """Monthly figures from the daily measurements. A month with too many missing days is left out. Limassol: the town garden until 2015, the new port since.
    A station that repeats another one's highs day by day for a month is a copying mistake in the file (Prodromos, August 2025) and is left out."""
    rows = met_rows()
    if 'DATE' not in rows[0][0] or 'RAIN' not in rows[0][4].upper(): raise ValueError('columns changed')
    at = {n: k for k, v in enumerate(STATION.values()) for n in v}; got = {}; same = {}
    for q in rows[1:]:
        if len(q) != 5 or q[1].strip() not in at: continue
        d, m, y = q[0].split('/'); n = q[1].strip()
        if n == (STATION['Limassol'][0] if y >= '2016' else STATION['Limassol'][1]): continue
        same.setdefault((f'{y}-{m}', at[n]), []).append((d, met_num(q[2]), met_num(q[3]))); v = met_num(q[col])
        if v is not None: got.setdefault(f'{y}-{m}', [[] for _ in STATION])[at[n]].append(v)
    if len(got) < 12 or set(at) - {q[1].strip() for q in rows[1:] if len(q) == 5}: raise ValueError('stations missing')
    copy = {(p, k) for (p, k), v in same.items() for j in range(k) if len(v) > 9 and v == same.get((p, j)) and any(x[1] is not None for x in v)}
    out = {p: [round(how(x), 1) if len(x) >= need and (p, k) not in copy else None for k, x in enumerate(r)] for p, r in sorted(got.items())}
    return list(STATION), {p: r for p, r in out.items() if any(x is not None for x in r)}, {'whole': 1, 'note': 'Stations: Athalassa (Nicosia), Limassol new port (town garden until 2015), Larnaca and Paphos airports, Prodromos (Troodos).'}
ARC, DAYV = 'https://archive-api.open-meteo.com/v1/archive', 'temperature_2m_max,temperature_2m_min,precipitation_sum'
def past_days(): return (*openmeteo('past_days', 2005, ARC, (DAYV, 'temperature_2m_max'), TOWN, mean), {'note': 'A model, used only for months the Department of Meteorology has not published yet.'})
def past_nights(): return (*openmeteo('past_nights', 2005, ARC, (DAYV, 'temperature_2m_min'), TOWN, mean), {'note': 'A model, used only for months the Department of Meteorology has not published yet.'})
def past_rain(): return (*openmeteo('past_rain', 2005, ARC, (DAYV, 'precipitation_sum'), TOWN, sum), {'note': 'A model, used only for months the Department of Meteorology has not published yet.'})
# the same NOAA set on three public servers; each stops answering at times, so they stand in for one another
SEA = (('https://oceanwatch.pifsc.noaa.gov/erddap/griddap/CRW_sst_v3_1', 'analysed_sst'), ('https://coastwatch.noaa.gov/erddap/griddap/noaacrwsstDaily', 'analysed_sst'),
       ('https://pae-paha.pacioos.hawaii.edu/erddap/griddap/dhw_5km', 'CRW_SST'))  # the last one lacks some days (5 in October 2026), so it comes last
def sea_text(dims, timeout):
    bad = []
    for base, var in SEA:
        try:
            t = text(f"{base}.csv?{urllib.parse.quote(var + dims, safe='():,')}", timeout=timeout, tries=1)
            if not t.startswith('time,latitude,longitude,') or t.count('\n') < 3: raise ValueError('not the expected table')
            return t
        except Exception as e: bad.append(f'{urllib.parse.urlsplit(base).netloc}: {type(e).__name__} {e}'[:90])
    raise ValueError('no server answered. ' + '; '.join(bad))
def past_sea():
    """Monthly average of the daily satellite reading, free to use from 2002 with NOAA Coral Reef Watch named.
    One request at a time: the server stops answering when pushed. All years take about 15 minutes, later runs seconds."""
    import collect
    now = dt.date.today(); old = collect.load('past_sea')
    start = dt.date(2005, 1, 1)
    if old:  # the last 2-3 months, or further back if it has not run for a while
        start = min((now.replace(day=1) - dt.timedelta(days=45)).replace(day=1), dt.date.fromisoformat(list(old['pts'])[-1] + '-01'))
    # one box holds all the coasts; every third column still hits each of their squares and keeps the reply small
    lats, lons = ([p[k] for p in COAST.values()] for k in (0, 1))
    box = f'[({max(lats)}):1:({min(lats)})][({min(lons)}):3:({max(lons)})]'
    cell = {(f'{a:.3f}', f'{o:.3f}'): n for n, (a, o) in enumerate(COAST.values())}
    got, latest, a = {}, start, start
    while a <= now:
        stop = dt.date(a.year, 12, 31)
        b = f'({stop}T12:00:00Z)' if stop < now - dt.timedelta(days=10) else '(last)'
        seen = set()
        for l in sea_text(f'[({a}T12:00:00Z):1:{b}]{box}', 60 if old else 180).strip().split('\n')[2:]:
            t, lat, lon, v = l.split(',')
            n = cell.get((f'{float(lat):.3f}', f'{float(lon):.3f}'))
            if n is None: continue
            day = dt.date.fromisoformat(t[:10]); seen.add(n)
            if v.strip() != 'NaN': got.setdefault(t[:7], [{} for _ in COAST])[n][day] = float(v); latest = max(latest, day)
        if len(seen) != len(COAST): raise ValueError(f'{a.year}: the reply does not hold every coast')
        if b == '(last)': break
        a = dt.date(a.year + 1, 1, 1); time.sleep(1)
    if (now - latest).days > 10: raise ValueError(f'the newest satellite reading is from {latest}')
    out = {}
    for m, x in sorted(got.items()):
        days = (dt.date(int(m[:4]) + int(m[5:]) // 12, int(m[5:]) % 12 + 1, 1) - dt.date(int(m[:4]), int(m[5:]), 1)).days
        need = 1 if m == f'{now:%Y-%m}' else .8 * days  # the running month is a figure 'so far'
        row = [round(mean(v.values()), 1) if len(v) >= need else None for v in x]
        if any(v is not None for v in row): out[m] = row
    if not out: raise ValueError('no month has enough readings')
    return list(COAST), out
def past_dust(): return openmeteo('past_dust', 2013, 'https://air-quality-api.open-meteo.com/v1/air-quality', ('pm2_5',) * 2, {k: v for k, v in TOWN.items() if k != 'Troodos'}, mean, True) + ({'note': 'A model. Its averages for Nicosia in 2022 to 2024 are about 30% below those of the official measuring stations. Good for the shape over time, not for the exact level.'},)
def quakes_month():
    """Number and strongest each month since 2005, in the same box. This year is asked for together with last year: in January it may have no earthquake yet, and the service then sends an empty reply."""
    import collect
    now = dt.date.today(); y0 = now.year - 1 if (collect.DATA / 'quakes_month.json').exists() else 2005; out = {}
    for y in range(y0, now.year):
        z = y + 1 if y < now.year - 1 else now.year + 1
        t = text(f'https://www.seismicportal.eu/fdsnws/event/1/query?minlat=33.8&maxlat=36.2&minlon=31.5&maxlon=35.2&start={y}-01-01&end={z}-01-01&limit=20000&format=text').strip().split('\n'); h = t[0].lstrip('#').split('|')
        for a in range(y, z):
            for m in range(1, 13 if a < now.year else now.month + 1): out[f'{a}-{m:02d}'] = [0, None]
        for l in t[1:]:
            r = dict(zip(h, l.split('|'))); o = out.get(r['Time'][:7])
            if o: o[0] += 1; o[1] = max(o[1] or 0, float(r['Magnitude']))
    return ['Number', 'Strongest'], out
def weekly(key, since):
    """The last rate of each week, and the newest one"""
    n, p = ecb(key, since); w = {}
    for d, v in sorted(p.items()): w[dt.date.fromisoformat(d).isocalendar()[:2]] = (d, v)
    return n, dict(w.values()), {'whole': True}
def quakes():
    """number and strongest earthquake a day, in a box around the island"""
    a = dt.date.today() - dt.timedelta(days=89)
    f = js(f'https://www.seismicportal.eu/fdsnws/event/1/query?minlat=33.8&maxlat=36.2&minlon=31.5&maxlon=35.2&start={a}&limit=2000&format=json')['features']
    out = {str(a + dt.timedelta(days=i)): [0, None] for i in range(90)}
    for x in f:
        p = x['properties']; r = out.setdefault(p['time'][:10], [0, None]); r[0] += 1; r[1] = max(r[1] or 0, p['mag'])
    return ['Number', 'Strongest'], out
def fuel():
    import openpyxl
    u = links('https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en', r'Prices_History.*\.xlsx')[0]
    s = openpyxl.load_workbook(io.BytesIO(get(u, timeout=120)), read_only=True, data_only=True)['Prices with taxes']
    it = s.iter_rows(values_only=True); h = [str(x or '').strip() for x in next(it)]
    c = [h.index(k) for k in ('CY_price_with_tax_euro95', 'CY_price_with_tax_diesel', 'EU_price_with_tax_euro95', 'EU_price_with_tax_diesel')]; out = {}
    for r in it:
        if isinstance(r[0], dt.datetime) and r[0].year >= 2005 and r[c[0]]:
            out[str(r[0].date())] = [round(r[i] / 1000, 4) if isinstance(r[i], (int, float)) else None for i in c]
    return ['Unleaded 95', 'Diesel', 'EU unleaded 95', 'EU diesel'], out
def badloans():
    import openpyxl
    u = links('https://www.centralbank.cy/en/licensing-supervision/banks/aggregate-cyprus-banking-sector-data', r'NPLs-.*\.xlsx')[0]
    s = openpyxl.load_workbook(io.BytesIO(get(quote(u), timeout=90)), read_only=True, data_only=True)['NPLs as from 31.12.2017']
    R = [list(r) for r in s.iter_rows(values_only=True, max_row=12)]
    di = next(i for i, r in enumerate(R) if any(isinstance(x, dt.datetime) for x in r)); hd = R[di + 1]
    tr = next(r for r in R if str(r[0] or '').startswith('Total Loans')); out = {}
    for j, x in enumerate(R[di]):
        if isinstance(x, dt.datetime):
            if not (str(hd[j]).startswith('Total loans') and str(hd[j + 1]).startswith('Non-perf')): raise ValueError('columns moved')
            out[f'{x:%Y-%m}'] = [round(tr[j + 1] / tr[j] * 100, 2), round(tr[j + 1] / 1e6, 3)]
    return ['Share of loans', 'Amount (€ bn)'], out
def homeprices():
    import xlrd
    u = links('https://www.centralbank.cy/en/publications/residential-property-price-indices', r'Data_RPPI.*\.xls')[0]
    s = xlrd.open_workbook(file_contents=get(quote(u))).sheet_by_name('English'); h = [str(x).strip() for x in s.row_values(4)]
    want = ['Flats', 'Houses', 'Nicosia', 'Limassol', 'Larnaca', 'Paphos', 'Famagusta']; c = [2] + [h.index(w) for w in want]
    if not str(s.cell_value(3, 2)).startswith('Residential Property'): raise ValueError('columns moved')
    y, out = '', {}
    for i in range(5, s.nrows):
        r = s.row_values(i)
        if r[0]: y = str(r[0])[:4]
        if re.fullmatch(r'Q[1-4]', str(r[1]).strip()) and y.isdigit(): out[f'{y}-{r[1].strip()}'] = [round(r[k], 2) if isinstance(r[k], float) else None for k in c]
    return ['All homes'] + want, out
DIST = ['Nicosia', 'Limassol', 'Larnaca', 'Paphos', 'Famagusta']
def contracts():
    import collect
    pages = 1 if (collect.DATA / 'contracts.json').exists() else 4  # older files only on the first run; before 2022 the file lacks a month
    idx = links('https://portal.dls.moi.gov.cy/en/statistics/', r'politirion-engrafon-\d{4}-kai-\d{4}/?$'); out = {}
    idx = sorted(set(idx), key=lambda u: re.findall(r'\d{4}', u)[-1], reverse=True)[:pages]
    for pg in reversed(idx):
        u = [x for x in links(pg, r'\.pdf$') if re.search('contract', x, re.I)][0]; tab = {}
        for t in pdf(u):
            who = next((d for d in DIST if d.upper() in t.upper().replace('LEMESOS', 'LIMASSOL')), 'All' if 'PANCYPRIAN' in t.upper() else None)
            for m in re.finditer(r'TOTAL\s+NUMBER\s+OF\s+REGISTERED\s+CONTRACTS?\s+OF\s+SALES?\s+(20\d\d)\s+([\d ,.]+)', t):
                v = [int(x.replace(',', '').replace('.', '')) for x in m[2].split()]
                if len(v) < 2: continue
                if sum(v[:-1]) != v[-1]: raise ValueError(f'{who} {m[1]}: months do not add up')
                tab[who, m[1]] = v[:-1]
        for (w, y), v in tab.items():
            if w == 'All':
                for i, n in enumerate(v):
                    row = [tab[d, y][i] for d in DIST]
                    if sum(row) != n: raise ValueError(f'{y}-{i+1}: districts do not add up')
                    out[f'{y}-{i+1:02d}'] = [n] + row
    if not out: raise ValueError('no table read')
    return ['All'] + DIST, out
def foreign():
    """Sale contracts with foreign buyers, all areas and each district. Older years are read once."""
    import collect
    base = 'https://portal.dls.moi.gov.cy/en/statistics/'; now = links(base, r'poliseon-se-allodapous-\d{4}')[0]; y1 = int(re.search(r'(\d{4})/?$', now)[1]); out = {}
    old = json.loads((collect.DATA / 'foreign.json').read_text(encoding='utf-8')) if (collect.DATA / 'foreign.json').exists() else {}
    y0 = y1 - 1 if min(old.get('pts') or {'9': 0}) < '2024' and len(old.get('names', [])) == 12 else 2023
    for y in range(y0, y1 + 1):
        u = links(re.sub(r'\d{4}(/?)$', rf'{y}\1', now), r'Foreign-Buyers.*\.pdf')[0]
        t = '\n'.join(pdf(u)); blocks, cur = [], []
        if 'REGISTERED CONTRACTS OF SALES' not in re.sub(r'\s+', ' ', t): raise ValueError('layout changed')
        for l in t.split('\n'):
            m = re.fullmatch(r'\s*(\d\d)/(\d{4})((?:\s+\d+){12})\s*', l)
            if m:
                if m[1] == '01' and cur: blocks.append(cur); cur = []
                v = [int(x) for x in m[3].split()]
                if int(m[2]) != y: raise ValueError(f'{m[2]} found in the file for {y}')
                if sum(v[0:10:2]) != v[10] or sum(v[1:10:2]) != v[11]: raise ValueError('districts do not add up')
                cur.append((f'{m[2]}-{m[1]}', v))
        blocks.append(cur)
        if len(blocks) != 4: raise ValueError(f'{len(blocks)} tables, expected 4')
        if any(len(b) != len(blocks[0]) for b in blocks): raise ValueError('tables of different length')
        out.update({k: v[10:] + v[:10] for k, v in blocks[2]})
    return ['EU buyers', 'Non-EU buyers'] + [f'{d}, {w}' for d in ('Nicosia', 'Famagusta', 'Larnaca', 'Limassol', 'Paphos') for w in ('EU', 'non-EU')], out
def airports():
    """From Eurostat: the airport company's own site does not allow republishing."""
    n, p = eurostat('avia_paoa', 'unit=PAS&tra_meas=PAS_CRD&schedule=TOTAL&tra_cov=TOTAL&freq=M', 'rep_airp', ['CY_LCLK', 'CY_LCPH'], geo=(), since='2004-01')
    return ['Larnaca', 'Paphos'], {k: v for k, v in p.items() if None not in v}
def country():
    """The table hides very small numbers, so what is left of the total goes to 'Other countries'."""
    raw, pts = cystat(PATH['2021010E'], 'MONTH', 'COUNTRY OF USUAL RESIDENCE', since='2015-01')
    names, idx = [], {}
    for i, n in enumerate(raw):
        n = re.sub(r'\s*\(.*', '', n).strip()
        if n != n.upper(): idx.setdefault(n, []).append(i)
    names = ['All', 'Other countries'] + list(idx); t = [x.strip() for x in raw].index('TOTAL'); out = {}
    for k, r in pts.items():
        v = [sum(r[i] for i in ii if r[i] is not None) or None for ii in idx.values()]; rest = r[t] - sum(x or 0 for x in v)
        if rest < 0: raise ValueError(f'{k}: countries add up to more than the total')
        out[k] = [r[t], rest] + v
    return names, out
def north_tourism():
    u = links('http://turizmplanlama.gov.ct.tr/', r'statistikleri/20\d\d/.*statistikleri.*\.pdf')[0]; out = {}
    t = '\n'.join(pdf(u)); i = t.find('Tablo 4.'); y = re.search(r'\(\s*(\d{4})-(\d{4})', t[i:i + 300])
    for l in t[i:i + 2500].split('\n'):
        w = l.split()
        if w and w[0] in TRM and len(w) == 10:
            n = [int(x.replace('.', '')) for x in (w[1], w[2], w[4], w[5], w[7], w[8])]
            if n[0] + n[2] != n[4] or n[1] + n[3] != n[5]: raise ValueError('columns do not add up')
            out[f'{y[1]}-{TRM[w[0]]:02d}'] = [n[0], n[2]]; out[f'{y[2]}-{TRM[w[0]]:02d}'] = [n[1], n[3]]
    if not out: raise ValueError('no table read')
    return ['From Turkey', 'From elsewhere'], out
def north_cpi():
    import xlrd
    u = links('https://istatistik.gov.ct.tr/', r'TUFE_ARSIV_YUZDE.*\.xls')[0]; b = xlrd.open_workbook(file_contents=get(quote(u))); out = {}
    s = next(s for s in b.sheets() if s.name.startswith('Bir önceki yılın aynı'))
    h = s.row_values(3)
    for i in range(4, s.nrows):
        r = s.row_values(i); m = TRM.get(str(r[0]).strip())
        if m:
            for j, y in enumerate(h):
                if isinstance(y, float) and y >= 2005 and isinstance(r[j], float): out[f'{int(y)}-{m:02d}'] = [round(r[j], 2)]
    return [''], out
def wiki():
    e = dt.date.today().replace(day=1) - dt.timedelta(days=1)
    j = js(f'https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Cyprus/monthly/20150701/{e:%Y%m%d}')
    return [''], {f"{x['timestamp'][:4]}-{x['timestamp'][4:6]}": [x['views']] for x in j['items']}
def refugees():
    j = js('https://api.unhcr.org/population/v1/population/?limit=100&yearFrom=2005&coa=CYP&cf_type=ISO')['items']
    # until the June report of the next year, a year's figure is a count at the middle of that year
    return ['Refugees', 'Asylum seekers'], {str(x['year']) + ('-06' if dt.date.today() < dt.date(x['year'] + 1, 6, 1) else ''): [int(x['refugees']), int(x['asylum_seekers'])] for x in j}, {'whole': True}
def power():
    k = ['TOTAL', 'O4000XBIO', 'RA300', 'RA420', 'BIOE']
    n, p = eurostat('nrg_cb_pem', 'unit=GWH', 'siec', since='2017-01')
    o = [n.index(x) for x in k if x in n]; got = [k[i] for i in range(len(k)) if k[i] in n]; out = {}
    t, a, b, c = (n.index(x) for x in ('TOTAL', 'O4000XBIO', 'RA300', 'RA420'))
    for q, r in p.items():
        if None in (r[t], r[a], r[b], r[c]): continue
        out[q] = [r[a], r[b], r[c], round(max(0, r[t] - r[a] - r[b] - r[c]), 2)]
    return ['Oil', 'Wind', 'Solar', 'Other'], out
def cpi_change():
    n, p = cystat(PATH['0410055E'], 'MONTH', BASE_YEAR='2025'); out = {}
    for k, v in p.items():
        q = f'{int(k[:4]) - 1}{k[4:]}'
        if k >= '2000' and q in p and p[q][0] and v[0]: out[k] = [round((v[0] / p[q][0] - 1) * 100, 1)]
    return [''], out

PATH = json.load(open(__import__('pathlib').Path(__file__).with_name('cystat_paths.json'), encoding='utf-8'))
C = lambda i, *a, **k: (lambda: cystat(PATH[i], *a, **k))
ES = lambda *a, **k: (lambda: eurostat(*a, **k))
EUR = lambda c, q, s: (lambda: eu(c, q, s))
CYS, EST = 'Statistical Service of Cyprus', 'Eurostat'
cyl = lambda i: 'https://cystatdb.cystat.gov.cy/pxweb/en/8.CYSTAT-DB/8.CYSTAT-DB__' + '__'.join(urllib.parse.quote(x) for x in PATH[i].rsplit('/', 1)[0].split('/')) + '/' + i + '.px/'
esl = lambda c: f'https://ec.europa.eu/eurostat/databrowser/view/{c}/default/table?lang=en'
D5 = ['Lefkosia', 'Lemesos', 'Larnaka', 'Pafos', 'Ammochostos']
# id, page, title, unit, source, link, table, days a new period may take, reader
S = [
 ('dams_now', 'today', 'Water in the dams', '%', 'Water Development Department', 'https://dams.wdd.moa.gov.cy/', 'api/latest', 10, dams_now),
 ('dams_size', 'energy', 'Size of each dam', 'million m³', 'Water Development Department', 'https://dams.wdd.moa.gov.cy/', 'api/data', 400, dams_size),
 ('weather', 'today', 'Air temperature', '°C', 'Department of Meteorology', 'https://www.dom.org.cy/', 'CyDoM.xml', 3, weather),
 ('air', 'today', 'Fine dust in the air (PM2.5)', 'µg/m³', 'Department of Labour Inspection', 'https://www.airquality.dli.mlsi.gov.cy/', 'all_stations_data_PM', 3, air),
 ('sea', 'today', 'Sea temperature', '°C', 'Open-Meteo (model)', 'https://open-meteo.com/en/docs/marine-weather-api', 'marine', 3, sea),
 ('quakes', 'today', 'Earthquakes around Cyprus', 'a day', 'European earthquake centre (EMSC)', 'https://www.seismicportal.eu/', 'fdsnws/event', 3, quakes),
 ('dams_each', 'energy', 'Water in each dam by month', '% full', 'Water Development Department', 'https://dams.wdd.moa.gov.cy/', 'api/historical', 62, dams_each),
 ('met_days', 'today', 'Average daytime high by month, measured', '°C', 'Department of Meteorology (stations)', 'https://www.data.gov.cy/index.php/el/dataset/megisti-elahisti-thermokrasia-kai-brohoptosi-se-imerisia-basi', 'daily file, MAX TEMP', 480, lambda: measured(2, mean, 25)),
 ('met_nights', 'today', 'Average night low by month, measured', '°C', 'Department of Meteorology (stations)', 'https://www.data.gov.cy/index.php/el/dataset/megisti-elahisti-thermokrasia-kai-brohoptosi-se-imerisia-basi', 'daily file, MIN TEMP', 480, lambda: measured(3, mean, 25)),
 ('met_rain', 'today', 'Rain by month, measured', 'mm', 'Department of Meteorology (stations)', 'https://www.data.gov.cy/index.php/el/dataset/megisti-elahisti-thermokrasia-kai-brohoptosi-se-imerisia-basi', 'daily file, Rain', 480, lambda: measured(4, sum, 27)),
 ('past_days', 'today', 'Average daytime high by month', '°C', 'Open-Meteo (model)', 'https://open-meteo.com/en/docs/historical-weather-api', 'ERA5, temperature_2m_max', 62, past_days),
 ('past_nights', 'today', 'Average night low by month', '°C', 'Open-Meteo (model)', 'https://open-meteo.com/en/docs/historical-weather-api', 'ERA5, temperature_2m_min', 62, past_nights),
 ('past_rain', 'today', 'Rain by month', 'mm', 'Open-Meteo (model)', 'https://open-meteo.com/en/docs/historical-weather-api', 'ERA5, precipitation_sum', 62, past_rain),
 ('past_sea', 'today', 'Sea temperature by month', '°C', 'NOAA Coral Reef Watch (satellite)', 'https://coralreefwatch.noaa.gov/product/5km/index_5km_sst.php', 'CRW_SST, 5 km', 62, past_sea),
 ('past_dust', 'today', 'Fine dust by month (PM2.5)', 'µg/m³', 'Open-Meteo (model)', 'https://open-meteo.com/en/docs/air-quality-api', 'CAMS, pm2_5', 62, past_dust),
 ('quakes_month', 'today', 'Earthquakes around Cyprus by month', 'a month', 'European earthquake centre (EMSC)', 'https://www.seismicportal.eu/', 'fdsnws/event', 62, quakes_month),
 ('fuel', 'today', 'Fuel prices', '€ a litre', 'EU Weekly Oil Bulletin', 'https://energy.ec.europa.eu/data-and-analysis/weekly-oil-bulletin_en', 'Prices history', 24, fuel),
 ('eurusd', 'money', 'One euro in US dollars', '$', 'European Central Bank', 'https://data.ecb.europa.eu/data/datasets/EXR/EXR.D.USD.EUR.SP00.A', 'EXR/D.USD.EUR.SP00.A', 8, lambda: weekly('EXR/D.USD.EUR.SP00.A', '1999')),

 ('pop', 'people', 'Population at the end of the month', 'thousand', CYS, cyl('1820020E'), '1820020E', 500, C('1820020E', 'MONTH')),
 ('pop_district', 'people', 'Population by district', 'thousand', CYS, cyl('1820055E'), '1820055E', 740, C('1820055E', 'YEAR', 'DISTRICT', ['Total'] + D5, URBAN='Total', NUMBER="Number (000's)")),
 ('citizens', 'people', 'Population by citizenship', 'people', CYS, cyl('1820035E'), '1820035E', 740, C('1820035E', 'YEAR', 'CITIZENSHIP', ['Total', 'Cypriot', 'Other European Union Citizens', 'Non European Union Citizens'], AGE='Total', SEX='Total')),
 ('ages', 'people', 'Population by age', 'people', CYS, cyl('1820035E'), '1820035E', 740, C('1820035E', 'YEAR', 'AGE GROUP', CITIZENSHIP='Total', SEX='Total')),
 ('births', 'people', 'Births', 'a year', CYS, cyl('1830010E'), '1830010E', 740, C('1830010E', 'YEAR', LIVE='Total')),
 ('deaths', 'people', 'Deaths', 'a year', CYS, cyl('1830210E'), '1830210E', 740, C('1830210E', 'YEAR', DEATHS='Total')),
 ('migration', 'people', 'People moving in and out', 'a year', CYS, cyl('1840010E'), '1840010E', 740, C('1840010E', 'YEAR', 'MIGRATION MOVEMENTS', ['Total of long term immigrants', 'Emigrants', 'Net migration'])),
 ('asylum', 'people', 'First asylum claims', 'a month', EST, esl('migr_asyappctzm'), 'migr_asyappctzm', 110, ES('migr_asyappctzm', 'citizen=TOTAL&sex=T&age=TOTAL&applicant=FRST', since='2008-01')),
 ('students', 'people', 'Students in higher education', 'students', CYS, cyl('0751010E'), '0751010E', 900, C('0751010E', 'SCHOOL YEAR', 'NATIONALITY', ['Total', 'Cypriots', 'Foreigners'], SEX='Total', CATEGORY='Total', TYPE='Total')),
 ('roads', 'people', 'Road deaths by year', 'a year', EST, esl('tran_r_acci'), 'tran_r_acci', 740, ES('tran_r_acci', 'unit=NR&victim=KIL', since='1990')),
 ('roads_who', 'people', 'Road deaths by who died', 'a year', EST, esl('tran_sf_roadus'), 'tran_sf_roadus', 1100, ES('tran_sf_roadus', 'unit=NR&age=TOTAL&sex=T', 'pers_cat', ['DRIV', 'PAS', 'PED'], since='1999', names=['Drivers and riders', 'Passengers', 'Pedestrians'])),
 ('offences', 'people', 'Offences recorded by the police', 'cases a year', EST, esl('crim_off_cat'), 'crim_off_cat', 900, ES('crim_off_cat', 'unit=NR', 'iccs', ['ICCS0501', 'ICCS0502', 'ICCS0601', 'ICCS0701', 'ICCS020111', 'ICCS0401', 'ICCS0101'], since='2008', names=['Burglary', 'Theft', 'Drugs', 'Fraud', 'Serious assault', 'Robbery', 'Murder'])),
 ('prison', 'people', 'People in prison', 'people', CYS, cyl('1943010E'), '1943010E', 740, C('1943010E', 'YEAR', STATUS='Total', CITIZENSHIP='Cypriots and Foreigners', AGE='Total', SEX='Total')),

 ('gdp', 'economy', 'Growth of the economy', '% on a year earlier, seasonally adjusted', CYS, cyl('0620005E'), '0620005E', 170, C('0620005E', 'QUARTER', MEASURE='In Real terms (% change compared to the same quarter of the previous year)', TYPE='Working day and seasonally adjusted data', NA='B1GQ Gross domestic product')),
 ('hicp', 'economy', 'Inflation, EU measure', '% on a year earlier', EST, esl('prc_hicp_minr'), 'prc_hicp_minr', 62, ES('prc_hicp_minr', 'unit=RCH_A&coicop18=TOTAL', geo=('CY', 'EU27_2020'), since='2001-01', names=['Cyprus', 'EU'])),
 ('cpi', 'economy', 'Inflation, national measure', '% on a year earlier', CYS + ' (change worked out here)', cyl('0410055E'), '0410055E', 62, cpi_change),
 ('jobless', 'economy', 'Unemployment', '% of workforce, seasonally adjusted', EST, esl('une_rt_m'), 'une_rt_m', 95, ES('une_rt_m', 's_adj=SA&unit=PC_ACT&sex=T', 'age', ['TOTAL', 'Y_LT25'], since='2000-01', names=['Everyone', 'Under 25'])),
 ('jobless_district', 'economy', 'Registered unemployed by district', 'people', CYS, cyl('0121040E'), '0121040E', 62, C('0121040E', 'MONTH', 'DISTRICT', ['Total', 'Lefkosia', 'Lemesos', 'Larnaka', 'Pafos', 'Ammochostos'], since='2003-01')),
 ('pay', 'economy', 'Average monthly pay', '€', CYS, cyl('1110010E'), '1110010E', 200, C('1110010E', 'QUARTER', 'INDICATOR', ['Average monthly earnings - Unadjusted (€)', '% change - same quarter of previous year'], SEX='Total')),
 ('wages', 'economy', 'Average monthly pay, seasonally adjusted', '€, seasonally adjusted', CYS, cyl('1110010E'), '1110010E', 200, C('1110010E', 'QUARTER', 'SEX', ['Total', 'Males', 'Females'], INDICATOR='Average monthly earnings - Seasonally Adjusted Data (€)')),
 ('minwage', 'economy', 'Minimum wage', '€ a month', EST, esl('earn_mw_cur'), 'earn_mw_cur', 230, ES('earn_mw_cur', 'currency=EUR', since='2023-S1')),
 ('debt', 'economy', 'Public debt', '% of GDP', EST, esl('gov_10q_ggdebt'), 'gov_10q_ggdebt', 220, ES('gov_10q_ggdebt', 'na_item=GD&sector=S13&unit=PC_GDP', since='2005-Q1')),
 ('balance', 'economy', 'Government surplus or deficit', '% of GDP', EST, esl('gov_10dd_edpt1'), 'gov_10dd_edpt1', 480, ES('gov_10dd_edpt1', 'na_item=B9&sector=S13&unit=PC_GDP', since='2005')),
 ('trade', 'economy', 'Trade in goods', '€ thousand', CYS, cyl('1000010E'), '1000010E', 80, C('1000010E', 'MONTH', 'TYPE OF TRADE', ['Imports (c.i.f.)', 'Exports (f.o.b.)'], since='2005-01', MEASURE='Thousand euro', REFERENCE='Monthly data', TYPE_OF_GOODS='Total goods', PARTNER='Total trade')),
 ('mood', 'economy', 'Consumer confidence', 'balance, seasonally adjusted', EST, esl('ei_bsco_m'), 'ei_bsco_m', 62, ES('ei_bsco_m', 'indic=BS-CSMCI&s_adj=SA&unit=BAL', since='2001-01')),
 ('poverty', 'economy', 'People at risk of poverty', '% of people', EST, esl('ilc_peps01n'), 'ilc_peps01n', 560, ES('ilc_peps01n', 'age=TOTAL&sex=T&unit=PC', since='2015')),

 ('homeprice', 'homes', 'Home prices', 'index, 2010 Q1 = 100', 'Central Bank of Cyprus', 'https://www.centralbank.cy/en/publications/residential-property-price-indices', 'Data_RPPI', 190, homeprices),
 ('contracts', 'homes', 'Property sale contracts', 'a month', 'Department of Lands and Surveys', 'https://portal.dls.moi.gov.cy/en/statistics/', 'Contracts of Sale', 62, contracts),
 ('foreign', 'homes', 'Sale contracts with foreign buyers', 'properties a month', 'Department of Lands and Surveys', 'https://portal.dls.moi.gov.cy/en/statistics/', 'Foreign Buyers', 62, foreign),
 ('permits', 'homes', 'New homes in building permits', 'homes a month', CYS, cyl('1440005E'), '1440005E', 110, C('1440005E', 'MONTH', since='2003-01', TYPE='RESIDENTIAL BUILDINGS', MEASUREMENT='Number', REFERENCE='Monthly data', NUMBER='Dwelling units')),
 ('sqm', 'homes', 'Median price per square metre', '€', CYS, cyl('0430041E'), '0430041E', 740, C('0430041E', 'YEAR', 'DISTRICT', D5, MEASURE='Median price per square metre (€)', RESIDENTIAL='Apartments')),
 ('mortgage', 'homes', 'Interest on new home loans', '%, fixed and floating rates together', 'European Central Bank', 'https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.CY.B.A2C.AM.R.A.2250.EUR.N', 'MIR/M.CY.B.A2C.AM.R.A.2250.EUR.N', 95, lambda: ecb('MIR/M.CY.B.A2C.AM.R.A.2250.EUR.N', '2008')),

 ('tourists', 'tourism', 'Tourist arrivals', 'a month', CYS, cyl('2021012E'), '2021012E', 62, C('2021012E', 'MONTH', since='2000-01', MEASURE='Number')),
 ('country', 'tourism', 'Tourists by country', 'a month', CYS, cyl('2021010E'), '2021010E', 62, country),
 ('tourmoney', 'tourism', 'Income from tourism', '€ million a month', CYS, cyl('2031010E'), '2031010E', 95, C('2031010E', 'MONTH', ARRIVALS='Revenue (€ mn)')),
 ('nights', 'tourism', 'Nights in hotels and other lodging', 'a month', EST, esl('tour_occ_nim'), 'tour_occ_nim', 130, ES('tour_occ_nim', 'c_resid=TOTAL&unit=NR&nace_r2=I551-I553', since='2000-01')),
 ('airports', 'tourism', 'Airport passengers', 'a month', EST, esl('avia_paoa'), 'avia_paoa', 110, airports),
 ('north_tourism', 'tourism', 'Arrivals by air and sea in the north', 'a month', 'Tourism Planning Department (north)', 'http://turizmplanlama.gov.ct.tr/', 'Table 4', 95, north_tourism),

 ('dams', 'energy', 'Water in the dams by month', '% full', 'Water Development Department', 'https://dams.wdd.moa.gov.cy/', 'api/data', 62, dams_month),
 ('power', 'energy', 'Electricity by source', 'GWh a month', EST, esl('nrg_cb_pem'), 'nrg_cb_pem', 130, power),
 ('elprice', 'energy', 'Electricity price for homes', '€ per kWh', EST, esl('nrg_pc_204'), 'nrg_pc_204', 320, ES('nrg_pc_204', 'tax=I_TAX&currency=EUR&nrg_cons=KWH2500-4999', geo=('CY', 'EU27_2020'), since='2007-S2', names=['Cyprus', 'EU'])),
 ('renew', 'energy', 'Energy from renewables', '% of all energy', EST, esl('nrg_ind_ren'), 'nrg_ind_ren', 560, ES('nrg_ind_ren', 'nrg_bal=REN&unit=PC', since='2004')),
 ('cars', 'energy', 'Newly registered vehicles by energy', 'vehicles a year', CYS, cyl('2230223E'), '2230223E', 560, C('2230223E', 'YEAR', 'ENERGY TYPE', ['Petrol', 'Diesel', 'Electric', 'Hybrid'], LICENSED='Registration of Motor Vehicles')),
 ('waste', 'energy', 'Household waste', 'thousand tonnes', CYS, cyl('1700010E'), '1700010E', 800, C('1700010E', 'YEAR', 'INDICATOR', ['Total waste generated', 'Amount of waste disposed to landfills', 'Amount of waste used for recycling, total'])),
 ('co2', 'energy', 'CO₂ per person', 'tonnes', 'Our World in Data', 'https://ourworldindata.org/grapher/co-emissions-per-capita?country=CYP', 'co-emissions-per-capita', 800, lambda: owid('co-emissions-per-capita', '1970')),

 ('newcars', 'money', 'New vehicle registrations', 'a month', CYS, cyl('2230020E'), '2230020E', 62, C('2230020E', 'MONTH', MEASURE='Number of registrations', VEHICLE='ROAD MOTOR VEHICLES: GRAND TOTAL')),
 ('newfirms', 'money', 'New business registrations', 'index, 2021 = 100', EST, esl('sts_rb_q'), 'sts_rb_q', 170, ES('sts_rb_q', 'indic_bt=REG&nace_r2=B-S_X_O_S94&unit=I21&s_adj=NSA', since='2015-Q1')),
 ('deposits', 'money', 'Household bank deposits', '€ million', 'European Central Bank', 'https://data.ecb.europa.eu/data/datasets/BSI/BSI.M.CY.N.A.L20.A.1.U6.2250.Z01.E', 'BSI/M.CY.N.A.L20.A.1.U6.2250.Z01.E', 65, lambda: ecb('BSI/M.CY.N.A.L20.A.1.U6.2250.Z01.E', '2006')),
 ('saving', 'money', 'Interest on one-year savings', '%', 'European Central Bank', 'https://data.ecb.europa.eu/data/datasets/MIR/MIR.M.CY.B.L22.F.R.A.2250.EUR.N', 'MIR/M.CY.B.L22.F.R.A.2250.EUR.N', 95, lambda: ecb('MIR/M.CY.B.L22.F.R.A.2250.EUR.N', '2008')),
 ('bond', 'money', 'Ten-year state borrowing cost', '%', 'European Central Bank', 'https://data.ecb.europa.eu/data/datasets/IRS/IRS.M.CY.L.L40.CI.0000.EUR.N.Z', 'IRS/M.CY.L.L40.CI.0000.EUR.N.Z', 65, lambda: ecb('IRS/M.CY.L.L40.CI.0000.EUR.N.Z')),
 ('badloans', 'money', 'Bad loans in banks', '% of loans', 'Central Bank of Cyprus (share worked out here)', 'https://www.centralbank.cy/en/licensing-supervision/banks/aggregate-cyprus-banking-sector-data', 'NPLs file', 150, badloans),

 ('eu_growth', 'world', 'Growth', '% on a year earlier', EST, esl('namq_10_gdp'), 'namq_10_gdp', 170, EUR('namq_10_gdp', 'na_item=B1GQ&unit=CLV_PCH_SM&s_adj=SCA', '2005-Q1')),
 ('eu_infl', 'world', 'Inflation', '% on a year earlier', EST, esl('prc_hicp_minr'), 'prc_hicp_minr', 62, EUR('prc_hicp_minr', 'unit=RCH_A&coicop18=TOTAL', '2005-01')),
 ('eu_jobless', 'world', 'Unemployment', '% of workforce', EST, esl('une_rt_m'), 'une_rt_m', 95, EUR('une_rt_m', 's_adj=SA&unit=PC_ACT&sex=T&age=TOTAL', '2005-01')),
 ('eu_debt', 'world', 'Public debt', '% of GDP', EST, esl('gov_10q_ggdebt'), 'gov_10q_ggdebt', 220, EUR('gov_10q_ggdebt', 'na_item=GD&sector=S13&unit=PC_GDP', '2005-Q1')),
 ('eu_wealth', 'world', 'GDP per person after prices', 'EU = 100', EST, esl('tec00114'), 'tec00114', 560, EUR('tec00114', '', '2000')),
 ('eu_homes', 'world', 'House price rise', '% on a year earlier', EST, esl('prc_hpi_q'), 'prc_hpi_q', 220, EUR('prc_hpi_q', 'purchase=TOTAL&unit=RCH_A', '2006-Q1')),
 ('eu_power', 'world', 'Electricity price for homes', '€ per kWh', EST, esl('nrg_pc_204'), 'nrg_pc_204', 320, EUR('nrg_pc_204', 'tax=I_TAX&currency=EUR&nrg_cons=KWH2500-4999', '2007-S2')),
 ('eu_life', 'world', 'Life expectancy', 'years', EST, esl('demo_mlexpec'), 'demo_mlexpec', 800, EUR('demo_mlexpec', 'sex=T&age=Y_LT1&unit=YR', '2000')),
 ('eu_kids', 'world', 'Children per woman', 'children', EST, esl('demo_find'), 'demo_find', 800, EUR('demo_find', 'indic_de=TOTFERRT', '2000')),
 ('eu_roads', 'world', 'Road deaths', 'per million people', EST, esl('tran_r_acci'), 'tran_r_acci', 740, EUR('tran_r_acci', 'unit=P_MHAB&victim=KIL', '2000')),
 ('eu_poverty', 'world', 'At risk of poverty', '% of people', EST, esl('ilc_peps01n'), 'ilc_peps01n', 560, EUR('ilc_peps01n', 'age=TOTAL&sex=T&unit=PC', '2015')),
 ('eu_renew', 'world', 'Energy from renewables', '% of all energy', EST, esl('nrg_ind_ren'), 'nrg_ind_ren', 800, EUR('nrg_ind_ren', 'nrg_bal=REN&unit=PC', '2004')),
 ('imf', 'world', 'International Monetary Fund forecast', '%', 'International Monetary Fund', 'https://www.imf.org/external/datamapper/profile/CYP', 'NGDP_RPCH, PCPIPCH, GGXWDG_NGDP', 9999, lambda: imf(['NGDP_RPCH', 'PCPIPCH', 'GGXWDG_NGDP'], ['Growth', 'Inflation', 'Debt, % of GDP'])),
 ('income', 'world', 'GDP per person', '$', 'World Bank', 'https://data.worldbank.org/indicator/NY.GDP.PCAP.CD?locations=CY', 'NY.GDP.PCAP.CD', 740, lambda: worldbank('NY.GDP.PCAP.CD')),
 ('hdi', 'world', 'Human development index', '0 to 1', 'Our World in Data, from UNDP', 'https://ourworldindata.org/grapher/human-development-index?country=CYP', 'human-development-index', 900, lambda: owid('human-development-index')),
 ('happy', 'world', 'Happiness score', '0 to 10', 'Our World in Data, from World Happiness Report', 'https://ourworldindata.org/grapher/happiness-cantril-ladder?country=CYP', 'happiness-cantril-ladder', 740, lambda: owid('happiness-cantril-ladder')),
 ('clean', 'world', 'Clean government score', '0 to 100', 'Our World in Data, from Transparency International', 'https://ourworldindata.org/grapher/ti-corruption-perception-index?country=CYP', 'ti-corruption-perception-index', 900, clean_score),
 ('refugees', 'world', 'Refugees and asylum seekers', 'people', 'UN Refugee Agency', 'https://www.unhcr.org/refugee-statistics/', 'population/v1', 740, refugees),
 ('wiki', 'world', 'Readers of the Cyprus page on Wikipedia', 'views a month', 'Wikimedia', 'https://pageviews.wmcloud.org/?project=en.wikipedia.org&pages=Cyprus', 'pageviews', 62, wiki),
 ('north_cpi', 'economy', 'Inflation in the north', '% on a year earlier', 'Statistical Institute (north)', 'https://istatistik.gov.ct.tr/', 'TUFE_ARSIV_YUZDE', 95, north_cpi),
]
LAPTOP = {'north_tourism', 'north_cpi'}  # these two sites do not answer GitHub's computers
