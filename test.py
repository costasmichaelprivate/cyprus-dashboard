"""Plants faults and checks that each one is caught. Uses a throwaway data folder, never data/.
   python test.py"""
import datetime as dt, json, os, pathlib, shutil, sys, tempfile
tmp = pathlib.Path(tempfile.mkdtemp()); os.environ['CYD_DATA'] = str(tmp)
import collect, twin, sources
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
shutil.rmtree(tmp); print(f'{len(bad)} failed'); sys.exit(bool(bad))
