"""Figures from sites that answer a person's browser but not a script (police, rating notices, rankings). Read by hand, stored with the source, the day they were read and the day a newer edition is due."""
import json, collect
# Long-term ratings of the state: only the days on which a rating changed. Checked line by line against table 12 of the ministry's yearly debt report.
RATE = {'S&P': 'B 2014-04-25 B+ 2014-10-24 BB- 2015-09-25 BB 2016-09-16 BB+ 2017-03-17 BBB- 2018-09-14 BBB 2022-09-02 BBB+ 2024-06-14 A- 2024-12-13 A 2026-09-18',
        'Fitch': 'B- 2014-04-25 B+ 2015-10-23 BB- 2016-10-21 BB 2017-10-20 BB+ 2018-04-20 BBB- 2018-10-19 BBB 2023-03-10 BBB+ 2024-06-07 A- 2024-12-06 A 2026-11-06',
        "Moody's": 'B3 2014-11-14 B1 2015-11-13 Ba3 2017-07-28 Ba2 2018-07-27 Ba1 2021-07-23 Baa2 2023-09-29 A3 2024-11-22',
        'DBRS': 'B(low) 2014-06-27 B 2015-12-04 BB(low) 2017-06-02 BB 2018-05-25 BBB(low) 2018-11-23 BBB 2022-04-08 BBB(high) 2023-09-29 A(low) 2025-03-21 A 2025-09-19'}
STEP = {'B-': 1, 'B': 2, 'B+': 3, 'BB-': 4, 'BB': 5, 'BB+': 6, 'BBB-': 7, 'BBB': 8, 'BBB+': 9, 'A-': 10, 'A': 11, 'A+': 12, 'B3': 1, 'B2': 2, 'B1': 3, 'Ba3': 4, 'Ba2': 5, 'Ba1': 6, 'Baa3': 7, 'Baa2': 8, 'Baa1': 9, 'A3': 10, 'A2': 11, 'A1': 12}
STEP |= {k[:-1] + e: STEP[k] for k in ('B-', 'BB-', 'BBB-', 'A-') for e in ('(low)',)} | {k[:-1] + '(high)': STEP[k] for k in ('B+', 'BB+', 'BBB+', 'A+')}
def ratings():
    """One row for each day on which any of the four changed, with the ratings then in force"""
    ch = {}
    for i, t in enumerate(RATE.values()):
        w = t.split()
        for r, d in zip(w[::2], w[1::2]): ch.setdefault(d, {})[i] = STEP[r]
    out, cur = {}, [None] * 4
    for d in sorted(ch):
        for i, v in ch[d].items(): cur[i] = v
        out[d] = list(cur)
    return out
POL = 'https://www.gov.cy/police/en/documents/statistical-data/'
H = [
 dict(id='fatal', page='people', title='Road deaths', unit='a year', source='Cyprus Police', url=POL + 'traffic-statistics/', table='Traffic-2021-2025', due='2027-04-30', names=[''], pts={'2021': [45], '2022': [37], '2023': [34], '2024': [41], '2025': [45]},
      note='2026: 37 deaths up to 30 December, from Philenews, which quotes the police. The police file covers only the first half of 2026 (20 deaths).', noteurl='https://www.philenews.com/kipros/koinonia/article/1814843/'),
 dict(id='fatal_who', page='people', title='Who died on the roads', unit='people', source='Cyprus Police', url=POL + 'traffic-statistics/', table='Traffic-2021-2025', due='2027-04-30', names=['Motorcyclists', 'Drivers', 'Pedestrians', 'Car passengers', 'Cyclists', 'Others'],
      pts={'2021': [11, 20, 6, 3, 1, 4], '2022': [9, 10, 6, 4, 4, 4], '2023': [5, 15, 7, 5, 1, 1], '2024': [10, 11, 10, 9, 1, 0], '2025': [17, 13, 9, 3, 3, 0]}),
 dict(id='crime', page='people', title='Serious crime cases', unit='cases a year', source='Cyprus Police', url=POL + 'criminality-statistic-data/serious-offenses-2/', table='Serious-Crime-2023-2025', due='2027-01-31', names=['Recorded', 'Solved'], pts={'2023': [5649, 4319], '2024': [6014, 4796], '2025': [6210, 4915]},
      note='Domestic violence became its own category in 2024, so 2023 is not fully comparable.'),
 dict(id='crime_type', page='people', title='Serious crime by type', unit='cases', source='Cyprus Police', url=POL + 'criminality-statistic-data/serious-offenses-2/', table='Serious-Crime-2023-2025', due='2027-01-31', names=['Property', 'Drugs', 'Domestic violence', 'Violence against women', 'Forgery', 'Damage to property', 'Online', 'Against persons', 'Other'],
      pts={'2024': [1910, 1079, 984, 481, 282, 260, 179, 207, 632], '2025': [1863, 1145, 1114, 462, 266, 262, 241, 227, 630]}),
 dict(id='ratings', page='money', title='Credit ratings of the state', unit='steps', source='Ministry of Finance, Macroeconomic Monitor', url='https://www.gov.cy/media/sites/11/2026/11/MOC-Nov-2026-EN-003.pdf', table='November 2026, page 5; earlier ratings from the yearly report on public debt', due='2027-03-20', names=list(RATE), pts=ratings(), noteurl='https://www.gov.cy/media/sites/11/2025/05/241231_Annual-Report-2024_EN_Final_ichris.pdf', note='Steps on one scale for the four agencies: 7 is BBB-, the lowest grade still seen as a safe investment. History to 2024 from table 12 of the ministry\'s yearly debt report; later changes from the agencies\' notices.', rows=[['S&P', 'A', 'Positive', '2026-09-18'], ['Fitch', 'A', 'Stable', '2026-11-06'], ['DBRS', 'A', 'Positive', '2026-09-04'], ["Moody's", 'A3', 'Stable', '2026-11-20']]),
 dict(id='outlook', page='economy', title='Four forecasts side by side', unit='% growth', source='University of Cyprus, Economics Research Centre', url='https://www.ucy.ac.cy/erc/wp-content/uploads/sites/125/2026/10/Economic_Outlook_10_2026.pdf', table='Issue 26/4, October 2026', due='2027-02-10', names=['University of Cyprus', 'Central Bank', 'Monetary Fund', 'Ministry of Finance'], pts={'2026': [3.2, 2.9, 2.9, 3.1], '2027': [3.1, 3.1, 3.2, 2.9]}, note='The centre expects inflation of 3.1% in 2026 and 2.3% in 2027.'),
 dict(id='ranks', page='world', title='World rankings', unit='', source='Transparency International, World Happiness Report', url='https://images.transparencycdn.org/images/CPI-2025-Report-EN.pdf', table='', due='2027-03-25', names=[], pts={}, rows=[['Clean government', 49, None, '2025', 'https://images.transparencycdn.org/images/CPI-2025-Report-EN.pdf', 'Transparency International'], ['Happiness', 62, None, '2025', 'https://data.worldhappiness.report/country/CYP', 'World Happiness Report']]),
 dict(id='gii', page='world', title='Rank in the Global Innovation Index', unit='place', source='World Intellectual Property Organization', url='https://www.wipo.int/edocs/gii-ranking/2026/cy.pdf', table='Cyprus GII ranking (2020-2026)', due='2027-10-15', names=['Overall', 'What the country puts in', 'What comes out'],
      pts={'2020': [29, 30, 26], '2021': [28, 31, 21], '2022': [27, 29, 20], '2023': [28, 33, 21], '2024': [27, 35, 17], '2025': [25, 36, 16], '2026': [29, 34, 20]}, note='Changes in the method affect comparisons between years.'),
 dict(id='north_pop', page='people', title='Population in the north, end of year', unit='people', source='State Planning Organization (north)', url='https://www.devplan.org/arsiv/yayinlar/SEG-2024-1772017453365.pdf', table='Main indicators 2024', due='2027-03-31', names=[''], pts={'2020': [382836], '2021': [390745], '2022': [399727], '2023': [476214], '2024': [489308]}, note='An estimate by the authorities there, not a count. The method changed from 2023, so the jump is not real growth. Read from a stored copy: on 31 Dec 2026 the publisher\'s site did not answer.'),
]
def main():
    for h in H:
        old = collect.load(h['id']) or {}
        d = {'first': '2026-12-31', 'log': [], 'read': '2026-12-31', 'changed': '2026-12-31', **old, **h, 'hand': True, 'state': 'ok', 'daily': False, 'age': 9999}
        if h['pts']: d['pts'] = collect.clean(h['names'], h['pts'])
        if h['id'] == 'ratings': assert all(STEP[r[1]] == list(h['pts'].values())[-1][h['names'].index(r[0])] for r in h['rows']), 'the history does not end at the ratings of today'
        collect.save(h['id'], d)
    print(len(H), 'hand-read sets stored')
if __name__ == '__main__': main()
