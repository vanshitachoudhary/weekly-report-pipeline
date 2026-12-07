# Weekly Report Pipeline

A small pipeline that **pulls a business's sales data, cleans it, and rebuilds a weekly report by itself every Monday.**

## What it does (4 steps, all in `pipeline.py`)
1. **Pull**: reads the data from a Google Sheet (published as CSV) or from `data/sales.csv`.
2. **Clean**: fixes dates and numbers, drops duplicates and unusable rows.
3. **Build**: works out sales, orders, customers and average order value for every week, and picks the latest *complete* week (Monday to Sunday). It compares that week with the week before and with the 4-week average.
4. **Write**: refreshes `docs/index.html` (the report), `output/weekly_summary.csv` and `output/weekly_summary.xlsx` (one row per week).

## How it runs every week
`.github/workflows/weekly_report.yml` is a GitHub Action. Every Monday at 09:00 India time it runs `pipeline.py` and saves the new report back into the repository. If the data link is broken the run fails and GitHub shows a red cross, so nobody reads a stale report by mistake.

## Set it up (about 10 minutes)
1. Create a new **public** repository on GitHub, for example `weekly-report-pipeline`.
2. Upload this whole folder (keep the hidden `.github` folder) with the git commands in the chat message, or with "Upload files" on GitHub.
3. Open the **Actions** tab, choose **Weekly report**, press **Run workflow**. Wait for the green tick. Now `docs/index.html` and `output/` are refreshed by the robot.
4. Turn on the report page: **Settings → Pages → Deploy from a branch → main → /docs → Save**. The page address is `https://<your-username>.github.io/weekly-report-pipeline/`.

## Connect a live Google Sheet (optional)
1. In your Google Sheet: **File → Share → Publish to web → choose the sheet tab and "Comma-separated values (.csv)" → Publish**. Copy the link.
2. In the repository: **Settings → Secrets and variables → Actions → New repository secret**. Name: `DATA_URL`. Value: the link.
3. The sheet needs these columns: `Order ID, Order Date, Customer ID, Region, Category, Product Name, Sales`.
From then on, every Monday the report is built from the sheet's newest rows. Without `DATA_URL` it uses `data/sales.csv`.

## Run it on your own computer
```
pip install -r requirements.txt
python pipeline.py
```
Then open `docs/index.html` in a browser.

## What was tested
- Sample data: Superstore sales, 9,800 order lines, 2015 to 2018. Latest complete week in it: 24 to 30 Dec 2018, sales $15,211, which is 21.8% below the week before. Checked by hand against the raw file: same numbers.
- Refresh test: with data only up to 12 Dec 2018 the report showed the week of 3 to 9 Dec; after the full data arrived it moved to the week of 24 to 30 Dec.
- Broken-link test: a wrong `DATA_URL` stops the run with an error (exit code 1).
- Not tested here: the GitHub Action itself, because it only runs inside your own GitHub account. Step 3 above is the test.
