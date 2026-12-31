"""Second route for the main figures: another publisher, or parts that must add up to a total."""
import json, sys
import collect, sources as s
L = lambda i: json.loads((collect.DATA / f'{i}.json').read_text(encoding='utf-8'))
def at(i, p, n=0): return L(i)['pts'][p][n]
def last(i, n=0): return next((p, r[n]) for p, r in reversed(list(L(i)['pts'].items())) if r[n] is not None)
def es(code, q, p): return next(iter(s.js(f'https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{code}?geo=CY&time={p}&{q}')['value'].values()), None)
def ec(key, p):
    n, r = s.ecb(key, p[:4]); return r[p][0]
def near(a, b, tol): return a is not None and b is not None and abs(a - b) <= tol
def worst(rows, tol):
    """of many (period, figure, second figure) the pair furthest apart; 'from to' says how much was compared"""
    rows = list(rows); p, a, b = max(rows, key=lambda r: abs(r[1] - r[2]))
    return f'{min(r[0] for r in rows)} to {max(r[0] for r in rows)}', a, b, tol
def checks():
    c = []
    def add(name, f):
        try: p, a, b, tol = f(); c.append((name, p, a, b, 'ok' if near(a, b, tol) else ('no second figure yet' if b is None else 'DIFFERENT')))
        except Exception as e: c.append((name, '', '', '', f'not checked: {type(e).__name__} {e}'[:90]))
    def births(): p, v = last('births'); return p, v, es('demo_gind', 'indic_de=LBIRTH', p), .01 * v
    def deaths(): p, v = last('deaths'); return p, v, es('demo_gind', 'indic_de=DEATH', p), .01 * v
    def people(): p, v = last('citizens'); return p, v, es('demo_gind', 'indic_de=JAN', str(int(p) + 1)), .005 * v
    def infl(): p, v = last('hicp'); return p, v, ec('HICP/M.CY.N.000000.4D0.ANR', p), .05
    def debt(): p, v = last('debt'); return p, v, ec('GFS/Q.N.CY.W0.S13.S1.C.L.LE.GD.T._Z.XDC_R_B1GQ_CY._T.F.V.N._T', p), .15
    def gdp(): p, v = last('gdp'); return p, v, es('namq_10_gdp', 'na_item=B1GQ&unit=CLV_PCH_SM&s_adj=SCA', p), .11
    def nat(): 
        d = L('country'); p = list(d['pts'])[-1]; r = d['pts'][p]; return p, at('tourists', p), sum(x or 0 for x in r[1:]), 0
    def ctot():
        p = list(L('citizens')['pts'])[-1]; r = L('citizens')['pts'][p]; return p, r[0], sum(r[1:]), 25
    def dist(): p = list(L('pop_district')['pts'])[-1]; r = L('pop_district')['pts'][p]; return p, r[0], round(sum(r[1:]), 1), .2
    def net(): p = list(L('migration')['pts'])[-1]; r = L('migration')['pts'][p]; return p, r[2], r[0] - r[1], 0
    def job(): p = list(L('jobless_district')['pts'])[-1]; r = L('jobless_district')['pts'][p]; return p, r[0], sum(r[1:]), 0
    def tour(): p, v = last('tourmoney'); return p, at('tourists', p), s.cystat(s.PATH['2031010E'], 'MONTH', since=p, ARRIVALS='Arrivals of tourists')[1][p][0], 0
    def road(): p, v = last('fatal'); return p, v, es('tran_r_acci', 'unit=NR&victim=KIL', p), 0
    def dam(): p = list(L('dams_now')['pts'])[-1]; return p, at('dams_now', p), at('dams', p[:7]), .3
    def dams_sum():
        each, size, all_ = L('dams_each'), L('dams_size'), L('dams')['pts']; cap = dict(zip(size['names'], list(size['pts'].values())[-1]))
        def together(r):
            have = [(x, cap[n]) for n, x in zip(each['names'], r) if x is not None]
            return round(sum(x * k for x, k in have) / sum(k for _, k in have), 2)
        return worst(((p, together(r), all_[p][0]) for p, r in each['pts'].items() if p in all_), .15)
    def buyers():  # both kinds of buyer, every month: districts against the total
        return worst(((p, r[k], sum(r[2 + k::2])) for p, r in L('foreign')['pts'].items() for k in (0, 1)), 0)
    def quake():
        day = L('quakes')['pts']; m = L('quakes_month')['pts']; now = f'{collect.today():%Y-%m}'
        full = [p for p in m if p < now and sum(d[:7] == p for d in day) == collect.end(p).day]
        p = full[-1]; return p, m[p][0], sum(r[0] for d, r in day.items() if d[:7] == p), 0
    def roads_police():
        e = L('roads')['pts']; return worst(((p, r[0], e[p][0]) for p, r in L('fatal')['pts'].items() if p in e), 0)
    def roads_parts():
        e = L('roads')['pts']; return worst(((p, e[p][0], sum(r)) for p, r in L('roads_who')['pts'].items() if p in e and p > '2013' and None not in r), 1)  # Eurostat also has 'unknown', and its two tables differ for 2013
    def job_all():  # only months that have all five districts
        return worst(((p, r[0], sum(r[1:])) for p, r in L('jobless_district')['pts'].items() if None not in r), 0)
    for n, f in (('Births', births), ('Deaths', deaths), ('Population', people), ('Inflation', infl), ('Public debt', debt), ('Growth', gdp), ('Tourists: countries add up', nat),
                 ('Citizenship adds up', ctot), ('Districts add up', dist), ('Net migration', net), ('Unemployed: districts add up', job), ('Tourists: two tables', tour), ('Road deaths: police and Eurostat', road), ('Dams: two feeds', dam), ('Dams: each dam adds up to all dams', dams_sum), ('Foreign buyers: districts add up', buyers),
                 ('Earthquakes: by month and by day', quake), ('Road deaths by year: Eurostat and police', roads_police), ('Road deaths: who died adds up', roads_parts), ('Unemployed: districts add up, all months', job_all)): add(n, f)
    return c
if __name__ == '__main__':
    r = checks()
    for x in r: print(' | '.join(map(str, x)))
    (collect.DATA / '_twin.json').write_text(json.dumps({'day': str(collect.today()), 'rows': r}, ensure_ascii=False), encoding='utf-8', newline='\n')
    sys.exit(any(x[4] == 'DIFFERENT' for x in r))
