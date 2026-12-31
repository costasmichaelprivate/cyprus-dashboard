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

GitHub runs all of this twice a day, and the live readings more often (`.github/workflows/update.yml`).

## Who owns the figures
The figures belong to their publishers and keep the publishers' terms, shown under **Source** on each card. Some are rearranged, renamed or worked out from two published figures; the publishers have not checked this page.
Map outline: Natural Earth, public domain. Fonts: DM Sans and JetBrains Mono, SIL Open Font License (see `fonts/`).
This page is a private project. It is not an official publication of any state or body.
