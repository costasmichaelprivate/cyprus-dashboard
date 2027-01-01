"""Plants faults and checks that each one is caught. Uses a throwaway data folder, never data/.
   python test.py"""
import datetime as dt, json, os, pathlib, shutil, sys, tempfile
tmp = pathlib.Path(tempfile.mkdtemp()); os.environ['CYD_DATA'] = str(tmp)
import collect, twin, sources, hand
bad = []
def ok(name, got, want):
    print('pass' if got == want else 'FAIL', '|', name, '' if got == want else f'| wanted {want}, got {got}')
    if got != want: bad.append(name)
def store(i): return json.loads((tmp / f'{i}.json').read_text(encoding='utf-8'))
base = {f'{y}-{m:02}': [100 + (y - 2023) * 5 + m] for y in (2023, 2024, 2025) for m in range(1, 13)}
def run(i, pts, names=('',), day='2026-01-10'):
    collect.today = lambda: dt.date.fromisoformat(day)
    def read():
        if isinstance(pts, Exception): raise pts
        return list(names), pts
    return collect.one((i, 'today', 'T', 'u', 'S', 'https://x', '', 90, read))[1]
def fresh(i): run(i, dict(base)); return store(i)['pts']
# a clean read is stored under the period it describes
ok('first read is stored', run('a', dict(base)), 'ok'); ok('stored under its own period', store('a')['pts']['2024-05'], [110])
ok('next month is added', run('a', {**base, '2026-01': [120]}), 'ok'); ok('no month lost', len(store('a')['pts']), 37)
# faults
for name, pts, want in (
    ('source does not answer', OSError('no answer'), 'FAILED'), ('source returns nothing', {}, 'FAILED'), ('every value blank', {'2026-01': [None]}, 'FAILED'),
    ('unknown date text', {**base, 'Jan 26': [1]}, 'FAILED'), ('a row with a missing column', {**base, '2026-01': [1, 2]}, 'FAILED'), ('text in place of a number', {**base, '2026-01': ['n/a']}, 'FAILED'),
    ('source goes back in time', {p: v for p, v in base.items() if p < '2025-06'}, 'HELD'), ('old months vanish', {p: v for p, v in base.items() if p[:4] != '2024'}, 'HELD'),
    ('decimal point lost', {**base, '2026-01': [12000]}, 'HELD'), ('another table served', {p: [v[0] * 3] for p, v in base.items()}, 'HELD')):
    keep = fresh('f'); ok(name, run('f', pts, day='2026-01-11'), want); ok('   last good figures kept', store('f')['pts'], keep); (tmp / 'f.json').unlink()
fresh('c'); ok('columns swapped for others', run('c', {p: v for p, v in base.items()}, names=('Other',)), 'HELD')
# an odd figure is let in only on a second day
fresh('o'); odd = {**base, '2026-01': [900]}
ok('odd figure, first day', run('o', odd, day='2026-01-11'), 'HELD'); ok('odd figure, same day again', run('o', odd, day='2026-01-11'), 'HELD'); ok('odd figure, next day', run('o', odd, day='2026-01-12'), 'ok')
fresh('p'); run('p', odd, day='2026-01-11'); ok('a different odd figure next day', run('p', {**base, '2026-01': [800]}, day='2026-01-12'), 'HELD')
# a later correction by the publisher is kept in the log
fresh('r'); run('r', {**base, '2025-12': [123]}, day='2026-02-01'); ok('publisher correction is used', store('r')['pts']['2025-12'], [123]); ok('publisher correction is logged', store('r')['log'][-1][1:], ['2025-12', '122 → 123'])
# broken sensors
ok('broken sensor alone', run('weather', {'2026-01-10': [-999]}), 'FAILED'); run('weather', {'2026-01-10': [15, -999]}, names=('A', 'B')); ok('broken sensor beside a good one', store('weather')['pts']['2026-01-10'], [15, None])
# the second-source check
ok('second source: equal', twin.near(4.6, 4.6, .05), True); ok('second source: different', twin.near(4.6, 4.9, .05), False); ok('second source: missing', twin.near(4.6, None, .05), False)
# the email alarm: reported after it lasts, then weekly, and forgotten when cured
import alarm
D = dt.date; seen = {}; days = []
for k in range(12):
    t = D(2026, 1, 1) + dt.timedelta(k); f = {'x': {'state': 'failed', 'pts': {'2026-01': [1]}, 'age': 90, 'read': '2025-12-31'}}
    seen, say = alarm.due(alarm.faults(f, {'rows': []}, t), seen, t); days += [k] * len(say)
ok('alarm for a dead source', days, [3, 10]); f['x']['state'] = 'ok'; ok('no alarm once cured', alarm.due(alarm.faults(f, {'rows': []}, t), seen, t), ({}, []))
ok('alarm for a late publisher', len(alarm.faults(f, {'rows': []}, D(2026, 6, 1))), 1); ok('alarm for disagreement', len(alarm.faults({}, {'rows': [['Births', '2025', 1, 2, 'DIFFERENT']]}, t)), 1)
# an empty or broken reply is asked for again, not taken as an answer
import io
real, nap = sources.urllib.request.urlopen, sources.time.sleep; sources.time.sleep = lambda s: None
def replies(*r): q = list(r); sources.urllib.request.urlopen = lambda *a, **k: io.BytesIO(q.pop(0))
def ask():
    try: return sources.js('https://test.invalid/x')
    except Exception as e: return type(e).__name__
replies(b'', b'{"a": 1}'); ok('empty reply, then a good one', ask(), {'a': 1}); replies(b'<html>busy', b'{"a": 1}'); ok('broken reply, then a good one', ask(), {'a': 1})
replies(b'', b'', b''); ok('only empty replies', ask(), 'ValueError'); sources.urllib.request.urlopen, sources.time.sleep = real, nap
# no two sets share a name, every link is https or a known http site
ids = [s[0] for s in sources.S]; ok('names are unique', len(ids), len(set(ids))); ok('links are web links', [s[0] for s in sources.S if not s[5].startswith('http')], [])
# older years put in front of a series are not a jump; a wild new figure still is
older = {f'{y}-{m:02}': [500] for y in (2020, 2021, 2022) for m in range(1, 13)}
fresh('h'); ok('older years are accepted', run('h', {**older, **base}), 'ok'); ok('older years are stored', store('h')['pts'].get('2020-01'), [500])
fresh('n'); ok('wild new figure beside older years', run('n', {**older, **base, '2026-01': [900]}), 'HELD')
# dates as the publishers write them
ok('one-digit month', sources.per('2003M8'), '2003-08'); ok('two-digit month', sources.per('2003M12'), '2003-12')
# dam readings: the 1st closes the month before, the 15th stands in only where the 1st is missing
got = sources.by_month({'2000-01-15': 5, '2000-02-01': 7, '2000-03-15': 9}, lambda r: r)
ok('reading of the 1st counts for the month before', got.get('2000-01'), 7); ok('and not for its own month', '2000-02' in got, False); ok('the 15th where the 1st is missing', got.get('2000-03'), 9)
# weather months: one with many days missing is left out, the running month stays
class Day(dt.date):
    @classmethod
    def today(cls): return cls(2026, 3, 4)
real = sources.dt, sources.js; sources.dt = type('D', (), {'date': Day, 'timedelta': dt.timedelta})
days = [f'2026-01-{d:02}' for d in range(1, 32)] + [f'2026-02-{d:02}' for d in range(1, 11)] + ['2026-03-01', '2026-03-02', '2026-03-03']
sources.js = lambda u, **k: [{'daily': {'time': days, 'v': [10] * len(days)}} for _ in range(2)]; sources._om.clear()
got = sources.openmeteo('om', 2026, 'https://test.invalid', ('v', 'v'), {'A': (1, 2), 'B': (3, 4)}, sources.mean)[1]; sources.dt, sources.js = real; sources._om.clear()
ok('full month is kept', got.get('2026-01'), [10, 10]); ok('month with too few days is left out', '2026-02' in got, False); ok('running month is kept', got.get('2026-03'), [10, 10])
# foreign buyers: a file that does not add up, or is for another year, is refused
real = sources.links, sources.pdf
sources.links = lambda u, pat: [u + '.pdf' if 'Foreign' in pat else 'https://test.invalid/poliseon-se-allodapous-2023']
def foreign(year, eu):
    row = f'01/{year} ' + ' '.join(map(str, [1, 2] * 5 + [eu, 10]))
    sources.pdf = lambda u: ['\n'.join(['REGISTERED CONTRACTS OF SALES'] + [row] * 4)]
    try: return sources.foreign()[1]
    except ValueError as e: return str(e)
ok('foreign buyers: a good file is read', foreign(2023, 5), {'2023-01': [5, 10] + [1, 2] * 5})
ok('foreign buyers: districts do not add up', foreign(2023, 6), 'districts do not add up')
ok('foreign buyers: file of the wrong year', foreign(2022, 5), '2022 found in the file for 2023'); sources.links, sources.pdf = real
# weekly rates: the last day of each week, also across the new year
real = sources.ecb
sources.ecb = lambda k, since: ([''], {d: [v] for d, v in (('2026-01-05', 4), ('2025-12-29', 1), ('2026-01-02', 2), ('2025-12-26', 0), ('2026-01-07', 5))})
ok('weekly keeps the last day of each week', sources.weekly('k', '2025')[1], {'2025-12-26': [0], '2026-01-02': [2], '2026-01-07': [5]}); sources.ecb = real
# the ratings history must end at the ratings of today
h = next(x for x in hand.H if x['id'] == 'ratings'); end = list(h['pts'].values())[-1]
ok('ratings history ends at today\'s ratings', [end[h['names'].index(r[0])] for r in h['rows']], [hand.STEP[r[1]] for r in h['rows']])
def by_hand():
    try: hand.main(); return 'stored'
    except AssertionError: return 'refused'
keep = h['rows']; h['rows'] = [[keep[0][0], 'BB', *keep[0][2:]], *keep[1:]]; ok('a wrong rating of today is caught', by_hand(), 'refused'); h['rows'] = keep
# sea: when one server is silent or sends a page instead of a table, the next one is asked
real = sources.text; asked = []; good = 'time,latitude,longitude,x\nUTC,a,b,c\n2026-12-01T12:00:00Z,34.625,33.125,21.8\n'
def servers(*says):
    asked.clear(); says = list(says)
    def f(u, **k):
        asked.append(u.split('/')[2]); x = says.pop(0)
        if isinstance(x, Exception): raise x
        return x
    sources.text = f
    try: return sources.sea_text('[x]', 1)
    except ValueError as e: return str(e)[:18]
ok('sea: the second server stands in', servers(OSError('silent'), good), good); ok('sea: a web page is not a table', (servers('<html>busy', good), len(set(asked))), (good, 2)); ok('sea: all silent is a fault', servers(OSError(), OSError(), OSError()), 'no server answered'); sources.text = real
shutil.rmtree(tmp); # measured weather: trace of rain, typing slips, and a station copied from another
def fake_met(copy):
    rows = [['\ufeffDATE', 'LOCATION', 'MAX TEMP (Celcius)', 'MIN TEMP (Celcius)', 'Rain (mm)'], ['01/01/2015', sources.STATION['Limassol'][0], '15', '8', '0']]
    for m in range(1, 13):
        for d in range(1, 29):
            for k, names in enumerate(sources.STATION.values()):
                j = 0 if copy and k == 4 and m == 8 else k
                rows.append([f'{d:02d}/{m:02d}/2025', names[-1], f'{20 + j + d / 10:.1f}' if (m, d, k) != (3, 1, 0) else '20..1', '10.0', 'tr' if d == 1 else '1' if d == 2 else ':' if m == 5 else '0'])
    return rows
_keep = sources._met[:]
sources._met[:] = fake_met(True); _hot = sources.measured(2, sources.mean, 25)[1]; _wet = sources.measured(4, sum, 27)[1]
ok('a station copied from another one is left out', _hot['2025-08'][4] is None and _hot['2025-08'][0] is not None and _hot['2025-07'][4] is not None, True)
ok('a typing slip (20..1) is read as 20.1', round(sum([20.1] + [20 + d / 10 for d in range(2, 29)]) / 28, 1), _hot['2025-03'][0])
ok('a trace of rain counts as 0, a missing day does not', _wet['2025-04'][0] == 1 and '2025-05' not in _wet, True)
sources._met[:] = _keep
# 1 January: no earthquake yet this year, and the service sends nothing for a year without one
class _jan(sources.dt.date):
    @classmethod
    def today(cls): return cls(2027, 1, 1)
def _sky(u, *a, **k):
    if 'start=2027' in u: raise ValueError('empty reply')
    return '#EventID|Time|Magnitude\n1|2026-12-30T01:00:00|3.1\n2|2026-12-30T02:00:00|2.0'
_t, _d = sources.text, sources.dt.date; sources.text, sources.dt.date = _sky, _jan
try: _q = sources.quakes_month()[1]
except ValueError as e: _q = {'2027-01': str(e), '2026-12': None}
sources.text, sources.dt.date = _t, _d
ok('a new year without an earthquake yet', (_q['2026-12'], _q['2027-01']), ([2, 3.1], [0, None]))
print(f'{len(bad)} failed'); sys.exit(bool(bad))
