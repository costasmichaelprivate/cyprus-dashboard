@echo off
rem Weekly: reads the two northern sources that refuse GitHub's computers, then sends the figures to GitHub.
cd /d "%~dp0"
git pull -q --rebase --autostash || exit /b 1
.venv\Scripts\python.exe -X utf8 collect.py laptop > laptop.log 2>&1
git add data/north_tourism.json data/north_cpi.json
git diff --cached --quiet && exit /b 0
git commit -q -m "Figures from the laptop" || exit /b 1
git push -q
