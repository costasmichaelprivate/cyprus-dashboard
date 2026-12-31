"""Packs data/ into one page: site/index.html, with the data files and fonts beside it."""
import json, pathlib, shutil, collect
R = pathlib.Path(__file__).parent; OUT = R / 'site'
NAME = {'Lefkosia': 'Nicosia', 'Lemesos': 'Limassol', 'Larnaka': 'Larnaca', 'Pafos': 'Paphos', 'Ammochostos': 'Famagusta', 'Other European Union Citizens': 'Other EU', 'Non European Union Citizens': 'Outside the EU',
        'Total of long term immigrants': 'Moved in', 'Emigrants': 'Moved out', 'Net migration': 'Difference', 'Imports (c.i.f.)': 'Imports', 'Exports (f.o.b.)': 'Exports', 'Average monthly earnings - Unadjusted (€)': 'Euro a month', '% change - same quarter of previous year': 'Change on a year earlier, %', 'Males': 'Men', 'Females': 'Women'}
TWIN = {'Births': 'births', 'Deaths': 'deaths', 'Population': 'citizens', 'Inflation': 'hicp', 'Public debt': 'debt', 'Growth': 'gdp', 'Tourists: countries add up': 'country', 'Citizenship adds up': 'citizens', 'Districts add up': 'pop_district',
        'Net migration': 'migration', 'Unemployed: districts add up': 'jobless_district', 'Tourists: two tables': 'tourists', 'Road deaths: police and Eurostat': 'fatal', 'Dams: two feeds': 'dams',
        'Dams: each dam adds up to all dams': 'dams_each', 'Foreign buyers: districts add up': 'foreign', 'Earthquakes: by month and by day': 'quakes_month', 'Road deaths by year: Eurostat and police': 'roads',
        'Road deaths: who died adds up': 'roads_who', 'Unemployed: districts add up, all months': 'jobless_district'}
def licence(src):
    for k, t in (('Statistical Service', '© Republic of Cyprus, Statistical Service. Free to reuse with the source named.'), ('Eurostat', '© European Union. Free to reuse with the source named.'), ('European Central Bank', 'Free to reuse with the source named.'),
                 ('Central Bank of Cyprus', 'Free to reuse with the source named.'), ('EMSC', 'CC BY 4.0. Credit: EMSC-CSEM SeismicPortal.'), ('Meteorology (stations)', 'CC BY 4.0.'), ('Meteorology', 'CC BY 4.0. First readings, not yet quality-checked.'), ('NOAA', 'Free to use with NOAA Coral Reef Watch named.'), ('Labour Inspection', 'CC BY 4.0.'),
                 ('Our World in Data', 'CC BY 4.0. The original publisher named by Our World in Data also has terms.'), ('World Bank', 'CC BY 4.0.'), ('Open-Meteo', 'CC BY 4.0. A model, not a measurement.'), ('Oil Bulletin', '© European Union. Free to reuse with the source named.'),
                 ('Monetary Fund', 'IMF data, World Economic Outlook. Free to reuse with the source named.'), ('UN Refugee', 'CC BY 4.0.'), ('Wikimedia', 'Public domain (CC0).')):
        if k in src: return t
    return 'No reuse terms found on the page. Quoted with the source named.'
def load():
    order = [s[0] for s in __import__('sources').S]; S = {}
    fs = {f.stem: json.loads(f.read_text(encoding='utf-8')) for f in collect.DATA.glob('*.json') if f.stem[0] != '_'}
    for i in order + sorted(set(fs) - set(order)):
        if i not in fs: continue
        d = fs[i]
        S[i] = {'g': d['page'], 't': d['title'], 'u': d['unit'], 'src': d['source'], 'url': d['url'], 'tab': d['table'], 'age': d['age'], 'n': [NAME.get(n, n) for n in d['names']], 'p': list(d['pts']), 'v': list(d['pts'].values()),
                'read': d['read'], 'chg': d.get('changed', d['read']), 'st': d['state'], 'err': d.get('error', ''), 'log': [x for x in d['log'] if x[1]][-4:], 'lic': licence(d['source'])}
        S[i] |= {k: d[k] for k in ('hand', 'due', 'note', 'noteurl', 'rows', 'time') if k in d}
    return S
def main():
    S = load(); tw = collect.DATA / '_twin.json'; t = json.loads(tw.read_text(encoding='utf-8')) if tw.exists() else {'rows': [], 'day': None}
    pack = {'day': str(collect.today()), 's': S, 'twinday': t['day'],
            'twin': [{'id': TWIN.get(n), 'n': n, 'p': p, 'a': a or None, 'b': b if b != '' else None, 's': s} for n, p, a, b, s in t['rows']]}
    js = json.dumps(pack, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    h = (R / 'template.html').read_text(encoding='utf-8'); assert h.count('/*DATA*/') == 1
    if OUT.exists(): shutil.rmtree(OUT)
    (OUT / 'data').mkdir(parents=True); shutil.copytree(R / 'fonts', OUT / 'fonts')
    for f in collect.DATA.glob('*.json'): shutil.copy(f, OUT / 'data' / f.name)
    (OUT / 'index.html').write_text(h.replace('/*DATA*/', js), encoding='utf-8', newline='\n')
    print(len(S), 'series,', (OUT / 'index.html').stat().st_size // 1024, 'KB')
if __name__ == '__main__': main()
