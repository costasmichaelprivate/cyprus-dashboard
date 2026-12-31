"""Decides whether the owner should get an email. Prints one line per lasting fault, nothing when all is well.
A fault is reported once it has lasted, then once a week while it lasts."""
import datetime as dt, json, re
import collect

def faults(files, twin, today):
    out = {}
    for i, d in files.items():
        if d.get('hand'):
            if dt.date.fromisoformat(d['due']) < today: out[f'{i}: read by hand, a newer edition should be out'] = 0
        elif d['state'] == 'held': out[f"{i}: new figure held back"] = 2
        elif d['state'] == 'failed': out[f'{i}: the source has stopped answering'] = 3
        elif (today - collect.end(list(d['pts'])[-1])).days > d['age']: out[f'{i}: no newer figure from the publisher, it may have moved'] = 0
        if i in ('north_tourism', 'north_cpi') and (today - dt.date.fromisoformat(d['read'])).days > 16: out[f'{i}: the weekly job on the laptop has not run'] = 0
    for r in twin['rows']:
        if r[4] == 'DIFFERENT': out[f'{r[0]}: two sources disagree, {r[2]} and {r[3]}'] = 1
    return out

def due(now, seen, today):
    """now: fault -> days to wait. seen: fault -> [first day, last day reported]"""
    keep, say = {}, []
    for f, wait in now.items():
        a, b = seen.get(f, [str(today), ''])
        if (today - dt.date.fromisoformat(a)).days >= wait and (not b or (today - dt.date.fromisoformat(b)).days >= 7): b = str(today); say.append(f)
        keep[f] = [a, b]
    return keep, say

if __name__ == '__main__':
    F = {f.stem: json.loads(f.read_text(encoding='utf-8')) for f in collect.DATA.glob('*.json') if f.stem[0] != '_'}
    T = collect.DATA / '_twin.json'; A = collect.DATA / '_alarm.json'; t = collect.today()
    keep, say = due(faults(F, json.loads(T.read_text(encoding='utf-8')), t), json.loads(A.read_text(encoding='utf-8')) if A.exists() else {}, t)
    A.write_text(json.dumps(keep, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print('\n'.join(re.sub(r'[^\w .,:%()-]', '', s) for s in say))
