"""Reads every source, checks it, and stores it in data/<id>.json.
   python collect.py            all sources
   python collect.py ids a b    only these
   python collect.py now        only the readings that change through the day
   python collect.py laptop     only the ones GitHub's computers cannot reach"""
import concurrent.futures as cf, datetime as dt, json, os, pathlib, re, sys, traceback
from zoneinfo import ZoneInfo
import sources

ROOT = pathlib.Path(__file__).parent
DATA = pathlib.Path(os.environ.get('CYD_DATA', ROOT / 'data'))

def today(): return dt.datetime.now(ZoneInfo('Asia/Nicosia')).date()

def end(p):
    """last day of the period a figure describes"""
    p = str(p)
    if re.fullmatch(r'\d{4}-\d\d-\d\d', p): return dt.date.fromisoformat(p)
    m = re.fullmatch(r'(\d{4})-Q(\d)', p)
    if m: y, mo = int(m[1]), int(m[2]) * 3
    elif (m := re.fullmatch(r'(\d{4})-S(\d)', p)): y, mo = int(m[1]), int(m[2]) * 6
    elif (m := re.fullmatch(r'(\d{4})-(\d\d)', p)): y, mo = int(m[1]), int(m[2])
    elif (m := re.fullmatch(r'(\d{4})/\d\d', p)): return dt.date(int(m[1]) + 1, 6, 30)
    elif re.fullmatch(r'\d{4}', p): y, mo = int(p), 12
    else: raise ValueError(f'unknown period {p}')
    return dt.date(y + mo // 12, mo % 12 + 1, 1) - dt.timedelta(days=1)

def clean(names, pts):
    out = {}
    for p, r in pts.items():
        end(p)
        if len(r) != len(names): raise ValueError(f'{p}: {len(r)} values for {len(names)} names')
        r = [None if x is None else (int(x) if float(x) == int(float(x)) else round(float(x), 5)) for x in r]
        if any(x is not None for x in r): out[p] = r
    if not out: raise ValueError('the source returned no figures')
    return dict(sorted(out.items(), key=lambda k: (end(k[0]), k[0])))

def problem(old, names, new):
    """None, or why the new figures must not replace the stored ones"""
    if not old: return None
    o = old['pts']; k = list(o)
    if old['daily']: return None if end(list(new)[-1]) >= end(k[-1]) else 'the source went back in time'
    if end(list(new)[-1]) < end(k[-1]): return f'the source went back in time, from {k[-1]} to {list(new)[-1]}'
    if sorted(names) != sorted(old['names']) and len(set(names) & set(old['names'])) < .8 * len(old['names']): return 'the columns changed'
    first = list(new)[0]; had = [p for p in k if end(p) >= end(first)]; gone = [p for p in had if p not in new]
    if len(gone) > max(1, .05 * len(had)): return f'{len(gone)} earlier periods disappeared'
    ix = [(names.index(n), i) for i, n in enumerate(old['names']) if n in names]
    far = 0; seen = 0
    for p in had:
        if p in new:
            for a, b in ix:
                x, y = new[p][a], o[p][b]
                if x is not None and y not in (None, 0): seen += 1; far += abs(x - y) > .25 * abs(y) and abs(x - y) > .5
    if seen >= 8 and far > .3 * seen: return 'more than a third of the past figures changed a lot'
    # a jump in a new period: far outside anything this series has done before
    fresh = [p for p in new if p not in o and end(p) > end(k[-1])]  # older years may be added later
    for a, b in ix:
        h = [r[b] for r in o.values() if r[b] is not None]
        if len(h) < 12: continue
        lo, hi = min(h), max(h); room = 1.0 * (hi - lo)
        for p in fresh:
            x = new[p][a]
            if x is not None and not lo - room <= x <= hi + room: return f'{p}: {x:g} is far outside the past range {lo:g} to {hi:g}'
    return None

def load(i):
    f = DATA / f'{i}.json'
    return json.loads(f.read_text(encoding='utf-8')) if f.exists() else None
def save(i, d):
    DATA.mkdir(exist_ok=True); f = DATA / f'{i}.json'; t = f.with_suffix('.tmp')
    t.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('"pts":{', '\n"pts":{\n').replace('],"', '],\n"'), encoding='utf-8', newline='\n'); t.replace(f)

DAILY = {'dams_now', 'weather', 'air', 'sea'}
RANGE = {'dams_now': (0, 115), 'weather': (-20, 50), 'air': (0, 2000), 'sea': (8, 36), 'past_days': (-15, 50), 'past_nights': (-20, 40), 'past_rain': (0, 1500), 'past_sea': (8, 36), 'past_dust': (0, 500), 'dams_each': (0, 115)}  # outside this is a broken sensor
def one(spec):
    i, page, title, unit, src, url, tab, age, read = spec; old = load(i); now = str(today())
    d = old or {'names': [], 'pts': {}, 'first': now, 'log': []}
    d.update(id=i, page=page, title=title, unit=unit, source=src, url=url, table=tab, age=age, daily=i in DAILY)
    try:
        names, pts, *more = read()
        if i in RANGE: lo, hi = RANGE[i]; pts = {p: [x if x is not None and lo <= x <= hi else None for x in r] for p, r in pts.items()}
        pts = clean(names, pts); why = problem(old, names, pts)
        if why:
            # the same odd figure on a second day is accepted: it is then the publisher's figure, not a glitch
            h = old.get('held') or {}
            sig = json.dumps([names, list(pts.items())[-1]])
            if 'far outside' in why and h.get('sig') == sig and h['day'] < now: why = None; d['log'].append([now, '', 'unusual figure confirmed on a second day'])
            else: d['held'] = {'why': why, 'day': h.get('day', now) if h.get('sig') == sig else now, 'sig': sig}; d['state'] = 'held'; d['error'] = why; save(i, d); return i, 'HELD', why
        d.pop('held', None); d.pop('error', None)
        if old:  # keep what changed for a past period
            ix = {n: k for k, n in enumerate(old['names'])}
            for p, r in pts.items():
                if p in old['pts'] and not d['daily']:
                    for k, n in enumerate(names):
                        if n in ix and old['pts'][p][ix[n]] not in (None, r[k]): d['log'].append([now, p, f"{n + ': ' if n else ''}{old['pts'][p][ix[n]]} → {r[k]}"])
            d['log'] = d['log'][-60:]
            if names == old['names'] and not (more and more[0].get('whole')): pts = {**old['pts'], **pts}; pts = dict(sorted(pts.items(), key=lambda k: (end(k[0]), k[0])))
        if d['daily']: pts = dict(list(pts.items())[-400:])
        if old is None or names != old['names'] or pts != old['pts']: d['changed'] = now
        d.update(names=names, pts=pts, read=now, state='ok', **(more[0] if more else {})); save(i, d)
        return i, 'ok', f"{len(pts)} periods, last {list(pts)[-1]} = {list(pts.values())[-1][:5]}"
    except Exception as e:
        d['error'] = f'{type(e).__name__}: {e}'[:200]; d['state'] = 'failed'
        if old: save(i, d)
        if os.environ.get('CYD_TRACE'): traceback.print_exc()
        return i, 'FAILED', d['error']

def main(a):
    S = sources.S
    if a and a[0] == 'ids': S = [s for s in S if s[0] in a[1:]]
    elif a and a[0] == 'now': S = [s for s in S if s[0] in DAILY | {'quakes'}]
    elif a and a[0] == 'laptop': S = [s for s in S if s[0] in sources.LAPTOP]
    elif os.environ.get('GITHUB_ACTIONS'): S = [s for s in S if s[0] not in sources.LAPTOP]
    # one line of work per website, so no site gets several calls at once
    host = {}
    for s in S: host.setdefault('cystat' if s[4].startswith('Statistical Service') else s[4].split(',')[0], []).append(s)
    with cf.ThreadPoolExecutor(10) as ex: res = [r for g in ex.map(lambda g: [one(s) for s in g], host.values()) for r in g]
    for r in res: print(' | '.join(r))
    bad = [r for r in res if r[1] != 'ok']; print(f'{len(res) - len(bad)} of {len(res)} read, {len(bad)} not')
    return res
if __name__ == '__main__': main(sys.argv[1:])
