# Zippto Night Owl — Are late-night orders making or losing money?

**Live dashboard:** https://kvspp79.github.io/data/
**Report:** https://kvspp79.github.io/data/report.html · **PDF:** https://kvspp79.github.io/data/report.pdf
**CFO memo:** [report/cfo-memo.md](report/cfo-memo.md) · **AI judgment:** [report/ai-judgment.md](report/ai-judgment.md)

## Answer in 30 seconds

Night delivery (00:00–04:00 IST, launched 28 Sep 2026) **loses ₹21.52 per order**,
while day orders earn **+₹97.17**. Night baskets are smaller (AOV ₹475.08 vs ₹575.30),
and keeping 16 stores open all night costs ₹70.23 per night order at only
32.75 orders/store-night (break-even: 47.22). Free delivery lifted night orders
per assigned user by **+14.85%** (95% CI +10.29 to +19.90%), but margin per assigned
user got worse (−₹24.59 vs −₹5.39 control) and the weekly lift decayed from
+36.57% to −0.03% by week 8 — novelty, not habit.

**Recommendation:** end blanket free delivery; keep night in Bengaluru/Mumbai with a
night fee (≥₹22) and/or minimum basket; shrink Hyderabad & Gurugram night stores
first (Hyderabad −₹52.14/order, Gurugram −₹50.65, Mumbai −₹9.41, Bengaluru −₹1.77).

## The 12 answers

| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning (16 weeks) | **316,981** |
| 2 | Net GMV by city since launch | Bengaluru ₹32,123,772 · Mumbai ₹29,164,027 · Gurugram ₹17,017,373 · Hyderabad ₹16,815,853 |
| 3 | Night share since launch | **16.89%** (29,343 of 173,726) |
| 4 | AOV night / day | **₹475.08 / ₹575.30** |
| 5 | On-time % night / day | **80.31% / 66.58%** |
| 6 | Contribution/order night / day | **−₹21.52 / +₹97.17** (refund-adjusted night −₹24.36) |
| 7 | Most negative city (night) | **Hyderabad, −₹52.14/order** |
| 8 | Night repeat rate | **85.72%** (7,687 of 8,968 customers) |
| 9 | Refund rate night / day | **2.72% / 1.81%** |
| 10 | Duplicate rows removed | **3,702** |
| 11 | Raw UTC-timestamp rows | **102,224** |
| 12 | Experiment orders/assigned user | Free **0.7467** · Control **0.6501** · Lift **+14.85%** |

Queries: [sql/answers.sql](sql/answers.sql) (run [sql/cleaning.sql](sql/cleaning.sql) first).
Every answer is also computed in Python and asserted equal in `tests/test_sql.py`.

## Architecture

```
data/raw/*.csv (provided zip, not committed)
        │
        ├── src/build.py ──► outputs/results.json + CSVs ──► docs/data.json ──► dashboard (docs/)
        │        │                                                    ▲
        │        └────► src/make_report.py ──► report/*.md, docs/report.html, report.pdf
        └── sql/cleaning.sql + sql/answers.sql ──► independent SQL cross-check (tests/)
```

One source of truth: dashboard, report, memo and answers all read the same
pipeline output, so numbers cannot drift between deliverables.

## Repository guide

| Path | What it is |
|---|---|
| `docs/` | Static dashboard (HTML/CSS/JS, no CDN) + `data.json` + `report.html`; served by GitHub Pages |
| `src/build.py` | Cleaning, 12 answers, unit economics, experiment, halo, forecast, dashboard data |
| `src/make_report.py` | Generates report, CFO memo, AI-judgment log, walkthrough, HTML + PDF |
| `sql/cleaning.sql`, `sql/answers.sql` | SQL cleaning + the 12 queries (SQLite dialect) |
| `notebook/analysis.ipynb` | Walkthrough notebook: load results, inspect answers/economics/experiment |
| `outputs/` | `results.json`, city/hour-band/weekly/experiment CSVs, filter cells |
| `report/` | Full report, 1-page CFO memo, AI judgment, walkthrough notes, submission links |
| `tests/` | SQL-vs-Python assertion for all 12 answers + result sanity checks |
| `.github/workflows/pages.yml` | Builds PDF and deploys dashboard + report to GitHub Pages |

## How to run (step by step)

1. Unzip the provided dataset into `data/raw/` so you have `data/raw/orders.csv`,
   `customers.csv`, `experiment_assignment.csv`, `stores.csv`, `riders.csv`,
   `cost_sheet.json`, `cost_rider_by_hour.csv`, `questions.md`.
   (Raw customer-level data is intentionally not committed to this public repo.)
2. Install dependencies: `pip install -r requirements.txt`
3. Build everything: `python3 src/build.py`
4. Generate report/PDF: `python3 src/make_report.py`
5. Verify: `python3 tests/test_sql.py && python3 tests/test_results.py`
6. View dashboard locally: `python3 -m http.server -d docs 8000` → http://localhost:8000
7. Deploy: push to `main`; GitHub Actions publishes `docs/` + `report.pdf` to Pages.

## How to use the dashboard

- **Filters** (city, hour band, week, experiment group) recompute KPIs and the
  overview charts from exact aggregated cells in `docs/data.json` (all 945
  filter combinations are precomputed, so distinct customers and repeat rate
  are exact for every slice — never summed across cells). Click a city in the
  city table to drill into it.
- **Unit economics:** city table, hour-band margins, waterfall, and the CFO
  simulator (fee, basket uplift, rider cost, active stores; total demand held
  fixed when stores change).
- **Experiment:** ITT lift with CI, margin per assigned user, weekly novelty decay.
- **Data quality / 12 answers:** ledger with rows affected and fixes; answer table.
- **Bonus:** daytime halo (DiD), 4-week forecast with intervals, ask-the-data
  (rule-based over predefined metrics — it cannot invent numbers).

## Definitions & formulas

- Night = 00:00–04:00 IST; since launch = ≥ 28 Sep 2026 00:00 IST.
- Cleaned = deduped by `order_id`, test orders excluded, delivered only for answers;
  city from store dimension; legacy POS UTC timestamps converted to IST.
- Refunds (`-R` rows, +6h) attributed to the original order's city/band/window.
- Net revenue = 22% × (GMV − discount) + delivery fee.
- Contribution = net revenue − rider cost by IST hour − ₹7 packaging
  − night-store allocation (16 stores × 56 nights × ₹2,300 ÷ night orders,
  including zero-order store-nights). Refund-adjusted sensitivity in report.
- Experiment = intention-to-treat over all assigned users (incl. zero orders);
  bootstrap CI for lift, Welch CIs for conversion/AOV/margin effects, balance
  + fee-compliance checks. On-time promise differs by band (15 min night,
  10 min day) and is flagged wherever on-time is compared.

## QA performed

- SQL (from raw CSVs) vs Python: all 12 answers match (`tests/test_sql.py`).
- Row bridge: 340,249 raw = 316,981 clean delivered + 3,702 duplicates + 900 test
  + 8,661 cancelled + 10,005 refunds.
- Dashboard filter cells: all 945 combinations checked; the all/all/all/all
  cell, the night cell (incl. repeat customers) and a weekly night slice
  (full week store cost) reconcile to headline numbers (`tests/test_results.py`).
- Forecast chosen by backtest MAPE among 4 candidates; intervals by residual bootstrap.
- Independent QA audit re-derived cleaning from raw data (duplicate pairs,
  refund linkage/timing, store-night coverage, experiment denominators) and
  tested alternative definitions; see the ambiguity audit in the report.

## Limitations

Costs from the provided sheet (flat per order/night); 8 post-launch weeks cannot
separate novelty from seasonality fully; forecast assumes no price/store changes.
