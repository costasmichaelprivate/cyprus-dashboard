# Cyprus in numbers

A public page of figures about Cyprus: https://costasmichaelprivate.github.io/cyprus-dashboard/

- Every figure is filed under the date it describes, not the date it was published.
- Every figure keeps its source, link, table and reading date beside it. Press **Source** on any card.
- A new figure that looks wrong is held back, and the last good one stays, marked.

| File | What it does |
|---|---|
| `sources.py` | one reader for each source |
| `hand.py` | figures read by hand from documents, with the date the next edition is due |
| `collect.py` | reads the sources, checks them, stores them in `data/` |
| `twin.py` | compares the main figures with a second source |
| `alarm.py` | decides when a lasting fault is reported |
| `build.py` | makes the page from `template.html` and `data/` |
| `test.py` | plants faults and checks that each is caught |
| `pagetest.js` | opens every tab and every large view in the browser and lists what is broken |

GitHub runs all of this twice a day, and the live readings more often (`.github/workflows/update.yml`).

## What is on the page
Every chart follows the period bar at the foot of the page: 5 years by default. Press a chart for the large view, with more figures, filters, a table and a file for Excel.

The year shown is the first period stored now.

**Live readings** (dams, air temperature, fine dust, sea temperature). One reading a day, kept for up to 400 days. Earthquakes are counted by day.

| Subject | By week or month | By quarter or half-year | By year |
|---|---|---|---|
| Today | weather measured at stations: daytime high, night low and rain from 2010, months not published yet from a model. Sea from 2005, fine dust from 2013 (a model). Earthquakes from 2005. Fuel prices, weekly from 2005 | | |
| People | first asylum claims 2008 | | births and deaths 1974, people moving 1981, road deaths 1990, who died on the roads 2005, police offences 2008, prison 2007, population by district 1992, by age and citizenship 2013, by month end to 2025 from 1974, students 1963/64, population in the north 2020. Police figures: road deaths 2021, serious crime 2023 |
| Economy | inflation: EU measure 2001, national 2020, north 2005. Unemployment 2000, registered unemployed 2003, trade 2005, consumer confidence 2001 | growth 1997, pay 2003, public debt 2005, minimum wage 2023 | surplus or deficit 2005, poverty 2015, forecasts for 2026 and 2027 |
| Homes | sale contracts 2022, foreign buyers 2023, building permits 2003, loan interest 2008 | home prices 2006 | price per square metre 2015 |
| Tourism | arrivals 2000, by country 2015, income 2001, nights 2000, airports 2004, north 2025 | | |
| Energy | dams, all and each one, from December 1987. Electricity by source 2017 | electricity price 2007 | size of each dam (today), renewables 2004, vehicles by energy 1995, waste 1996, carbon dioxide 1970 |
| Money | euro in dollars, weekly from 1999. New vehicles 2009, bank deposits 2006, savings interest 2008, state borrowing cost 2003 | new businesses 2021, bad loans from December 2017 | credit ratings, each change from 2014 |
| World | Wikipedia views 2015, inflation and unemployment in the EU 2005 | EU growth and debt 2005, EU house prices 2006, EU electricity price 2007 | other EU comparisons from 2000 to 2015, Monetary Fund forecast 1995 to 2031, income 1995, development 1990, happiness 2011, clean government 2012, innovation rank 2020, refugees 1968, world rankings (latest only) |

## Who owns the figures
The figures belong to their publishers and keep the publishers' terms, shown under **Source** on each card. Some are rearranged, renamed or worked out from two published figures; the publishers have not checked this page.
Fonts: DM Sans and JetBrains Mono, SIL Open Font License (see `fonts/`).
This page is a private project. It is not an official publication of any state or body.
