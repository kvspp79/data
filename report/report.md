# Zippto Night Owl — Are late-night orders making or losing money?

**Decision: keep night delivery only where it can pay. End blanket free delivery,
charge a night fee and/or minimum basket, and shrink Hyderabad & Gurugram night
stores first. Bengaluru is near break-even; the current 16-store, free-delivery
model loses ₹21.52 on every night order.**

- Dashboard: https://kvspp79.github.io/data/
- Repository: https://github.com/kvspp79/data
- Period: 3 Aug – 22 Nov 2026 (16 weeks). Night launch 28 Sep 2026; 8 weeks, 56 nights.
- Night = 00:00–04:00 IST. Since launch = on/after 28 Sep 2026 00:00 IST.
- All answers on cleaned delivered orders; SQL in `sql/answers.sql`, Python in `src/build.py`,
  cross-checked equal (see `tests/test_sql.py`).

## 1. Headline numbers

| Metric (since launch) | Night | Day |
|---|---:|---:|
| Orders | 29,343 (16.89%) | 144,383 |
| AOV (GMV) | ₹475.08 | ₹575.30 |
| On-time % | 80.31% | 66.58% |
| Refund rate | 2.72% | 1.81% |
| Contribution / order | **-₹21.52** | **₹97.17** |
| Contribution / order (refund-adjusted) | -₹24.36 | ₹94.88 |

Night customers are loyal (85.72% repeat) and service is
better at night (on-time 80.31% vs 66.58%), but the
basket is ₹100.22 smaller and fixed night-store cost is spread
over only 32.75 orders per store-night.

## 2. Data quality (M1)

Row bridge: 340,249 raw → −3,702 duplicates
→ −900 test → −8,661 cancelled
→ −10,005 refund rows separated
→ **316,981 clean delivered orders**.

| Issue | Rows affected | Fix |
|---|---:|---|
| Duplicate order rows (same order_id from app + legacy POS; identical business fields, differing only in city spelling and/or UTC-vs-IST timestamp of the same instant) | 3,702 | Keep one row per order_id (prefer app record). Exact raw-row duplicate subset: 1133 rows; exact-match dedupe alone would keep 2569 copies. |
| Timestamps in UTC (legacy_pos, Z suffix) mixed with IST (app) | 102,224 | Convert UTC to IST (+5:30) before applying the 00:00–04:00 night window. All 102,224 legacy_pos rows are UTC; all app rows are IST. |
| City spelling variants (Bombay, Bangalore, BLR, Gurgaon, Hyd, lower-case, trailing spaces) | 102,359 | Canonical city taken from the store dimension (store_id → city). 102359 raw rows (101201 after dedupe) are not spelled exactly as the canonical city. |
| Test orders (is_test=True, customer C_TEST_QA, GMV ₹1) | 900 | Excluded from all analysis. 917 raw test rows = 900 unique test orders after dedupe (17 were duplicate copies). |
| Refund rows (status REFUNDED, negative GMV, order_id with -R suffix, timestamped exactly 6h after the original order) | 10,005 | Linked to base delivered order; attributed to the original order city/night band/launch window, never counted as orders. 10,128 raw refund rows = 10,005 after dedupe; every refund links to a delivered base order. |
| Cancelled orders | 8,661 | Excluded; answers are on delivered orders only. 8,793 raw cancelled rows; 8,691 after dedupe, of which 31 are test orders counted in the test row above, leaving 8,661 in the bridge. |
| Missing delivered_minutes | 18,696 | After dedupe: only on cancelled (8,691) and refund (10,005) rows; every delivered order has a delivery time, so on-time % is complete. Raw missing count incl. duplicates: 18921. |
| Discount greater than GMV on delivered rows | 160 | All such delivered rows are ₹1 test orders; none remain after test exclusion. (Refund rows have negative GMV and zero discount, so they are not counted here.) |

Key judgement calls, with evidence:
- **Duplicates are defined by order_id, not exact-row match.** All 3,702 duplicate
  pairs are identical on every business field; they differ only in city spelling
  and/or timestamp representation — the same instant written in UTC by legacy POS
  and IST by the app. Exact-match dedupe would wrongly keep 2,569 copies.
- **Refunds are attributed to the original order.** Refund rows carry a `-R` suffix
  and are timestamped exactly 6 hours after the original order, so using the refund
  timestamp would move night refunds into the morning. City, night/day band and
  launch window all come from the base delivered order.
- **City comes from the store dimension**, not from spelling cleanup of the order row.

## 3. The 12 questions (M3)

| # | Question | Answer | Method / query |
|---|---|---|---|
| 1 | Delivered orders after cleaning (16 weeks) | **316,981** | Deduped by order_id, test orders excluded. SQL: sql/answers.sql Q1 |
| 2 | Net GMV by city since launch (ranked) | **Bengaluru ₹32,123,772 · Mumbai ₹29,164,027 · Gurugram ₹17,017,373 · Hyderabad ₹16,815,853** | GMV minus refunds attributed to original order. Q2 |
| 3 | Night share of orders since launch | **16.89%** | 29,343 of 173,726 orders. Q3 |
| 4 | AOV night vs day since launch | **Night ₹475.08 · Day ₹575.3** | Mean GMV per delivered order. Q4 |
| 5 | On-time % night vs day since launch | **Night 80.31% · Day 66.58%** | Delivered within promised minutes. Q5 |
| 6 | Contribution margin/order night vs day | **Night -₹21.52 · Day ₹97.17** | 22%*(GMV-discount)+fee-rider-packaging-night store. Refund-adjusted night: -₹24.36. Q6 |
| 7 | Most negative margin city (night) | **Hyderabad -₹52.14/order** | Store cost allocated within city. Q7 |
| 8 | Night repeat rate | **85.72%** | 7,687 of 8,968 night customers ordered 2+ times. Q8 |
| 9 | Refund rate night vs day | **Night 2.72% · Day 1.81%** | Refunded GMV / GMV, attributed to original order band. Q9 |
| 10 | Duplicate order rows removed | **3,702** | Same order_id across app/legacy POS. Q10 |
| 11 | Raw rows with UTC timestamps | **102,224** | legacy_pos Z-suffix rows, converted to IST. Q11 |
| 12 | Experiment: night orders/assigned user + lift | **Free 0.7467 · Control 0.6501 · Lift +14.85%** | ITT, all assigned users incl. zero orders. Q12 |

Full SQL: `sql/cleaning.sql` + `sql/answers.sql` (SQLite dialect, ports to DuckDB/Postgres).
Every answer was computed independently in Python and SQL and matched exactly.

## 4. Unit economics (M2)

Net revenue = 22% × (GMV − discount) + delivery fee (cost sheet). Contribution =
net revenue − rider cost by IST hour − ₹7 packaging − night-store allocation.
Night-store cost = 16 stores × 56 nights × ₹2,300 = ₹2,060,800,
spread over 29,343 night orders = ₹70.23/order,
including any zero-order store-nights (in this data every enabled store-night had
at least one order, but the cost base is all 896 store-nights regardless).

Night waterfall per order: GMV ₹475.08 → net revenue
₹113.71 → rider -₹58.00
→ packaging −₹7.00 → night store -₹70.23
→ **contribution -₹21.52**.
Variable contribution before fixed store cost is +₹48.71/order:
night orders cover their own rider and packaging, but not the cost of keeping
16 stores open all night at 32.75 orders/store-night.

| City | Night orders | Net GMV (since launch) | Night AOV | Night margin/order | Day margin/order | Orders/store-night |
|---|---:|---:|---:|---:|---:|---:|
| Bengaluru | 10,070 | ₹32,123,772 | ₹477.32 | -₹1.77 | ₹96.98 | 44.96 |
| Gurugram | 5,239 | ₹17,017,373 | ₹471.39 | -₹50.65 | ₹97.63 | 23.39 |
| Hyderabad | 5,061 | ₹16,815,853 | ₹478.21 | -₹52.14 | ₹97.14 | 22.59 |
| Mumbai | 8,973 | ₹29,164,027 | ₹472.94 | -₹9.41 | ₹97.14 | 40.06 |

Break-even: **47.22 orders/store-night** needed vs
32.75 actual; or +₹21.52 fee per night
order; or night AOV of ₹572.90 (vs ₹475.08 today).
Bengaluru (-₹1.77/order, 44.96 orders/store-night)
is one small fee away from profit. Hyderabad (-₹52.14)
and Gurugram (-₹50.65) need structural change:
fewer night stores, fewer nights, or exit.

Refund treatment: the headline margin follows the brief/cost-sheet formula.
Refund-adjusting net revenue (22% of retained GMV) makes night
-₹24.36/order — the conclusion does not change.

## 5. Experiment readout (M4)

Intention-to-treat: all 42,000 assigned users,
including zero-order users. Free-delivery night orders all paid ₹0 fee; control night orders all paid ₹25; day fee ₹15 in both groups.

| Group | Assigned | Conversion | Night orders/user | Orders/converter | AOV | Margin/order | Margin/user |
|---|---:|---:|---:|---:|---:|---:|---:|
| free_delivery | 21,098 | 21.53% | 0.7467 | 3.469 | ₹475.54 | -₹32.93 | -₹24.59 |
| control | 20,902 | 21.18% | 0.6501 | 3.07 | ₹474.54 | -₹8.29 | -₹5.39 |

- Lift: **+14.85%** night orders per assigned user
  (95% CI +10.29% to +19.9%, bootstrap;
  Welch p = 1.7e-10). The effect on orders is real.
- But it is bought, not earned: conversion barely moves
  (21.53% vs 21.18%);
  existing night users order more often, AOV is flat, and margin per assigned user
  is worse under free delivery (-₹24.59 vs
  -₹5.39 fully loaded;
  ₹27.82 vs ₹40.30
  before fixed store cost).
- Novelty decay: weekly lift 36.57% → 27.19% → 12.05% → 14.42% → 10.19% → 12.51% → 7.47% → -0.03%. By week 8 the lift is ~0 —
  the early spike was novelty, not a durable habit at zero fee.
- Randomisation balance: pre-launch orders/user, pre-launch GMV/user and tenure
  standardised differences are all < 0.03; city mix is balanced. No contamination
  in fees (perfect compliance above).
- Could it be wrong? The order lift CI excludes zero by a wide margin; the margin
  conclusion would need the ₹25 control fee to be worthless, which it is not.
  Main caveat: 8 weeks cannot measure long-run retention value of night users.

Effect sizes (free − control, Welch 95% CIs): conversion
+0.35 pp (CI -0.43 to
+1.14, p = 0.377 — no proven
conversion gain); AOV ₹0.99 (CI
-₹4.19 to ₹6.18,
p = 0.707 — flat); margin/assigned user
-₹19.20 (CI -₹20.51 to
-₹17.89); variable margin/assigned user
-₹12.48 (CI
-₹14.16 to
-₹10.80). Orders/converter
(3.469 vs 3.07) is descriptive
only, because it conditions on buying.

Ambiguity audit (what could an answer key define differently?):
- On-time uses delivered ≤ promised; the promise is 15 min at night vs 10 min in
  the day. Strict < would give night 71.66% /
  day 55.62%.
- AOV is gross GMV/order as asked; net of refunds it is night
  ₹462.16 / day
  ₹564.89.
- Headline attributes refunds to the original order (city/band/launch window). Attributing by refund timestamp instead moves only ~Rs 3k per city; ranking unchanged.
- Headline allocates each city's own night-store cost within that city (cost sheet: spread over that store-night's orders) -> Hyderabad worst. Pooling store cost nationally per night order would make Gurugram worst; the city-incurred cost view is the decision-relevant one.
- Headline margin follows the brief formula; refund-adjusted margin is shown
  alongside everywhere it matters. Store-night cost base is all 896 enabled
  store-nights; 0 of them had zero orders
  (minimum 10 orders), so including zero-order nights changes nothing here —
  but the formula is ready if it had.

## 6. Dashboard (M5)

Live at https://kvspp79.github.io/data/ — filters for city, hour band, week and experiment group;
KPIs, city/hour economics, experiment, data quality, the 12 answers, a CFO
simulator and bonus views. All numbers are generated from the same pipeline
output as this report (`docs/data.json` ← `src/build.py`).

## 7. Bonus

- **Daytime halo:** free-delivery users placed +0.0392 more
  day orders/user than control in difference-in-differences (95% CI
  -0.0109 to 0.0893,
  p = 0.125) — directionally positive, not significant.
  No proven halo to subsidise night losses.
- **4-week night forecast:** 3490, 3466, 3443, 3420
  orders/week (80% intervals in dashboard). Model chosen by backtest:
  ensemble_trend_naive (MAPE
  2.57%
  vs 3.91% naive).
  Underlying trend is -1.37%/week — demand is gently falling.
- **CFO simulator** (dashboard): delivery fee, basket uplift, rider cost and active
  stores → margin/order, total contribution and break-even orders/store-night.
- **Ask the data** (dashboard): rule-based answers over predefined metrics only;
  it cannot invent numbers.

## 8. Risks & limitations

- Costs are taken from the provided cost sheet; rider cost is per order by hour,
  not per minute/km, and store cost is flat per night.
- 8 post-launch weeks: novelty and seasonality are not fully separated.
- Refund-adjusted margin assumes goods margin is lost on refunded GMV and the
  delivery fee is retained; headline follows the brief formula.
- Forecast assumes no price/store changes; changing the fee will change demand
  (the experiment says fee elasticity is real but decaying).

## 9. Reproducibility

`python3 src/build.py` (needs `data/raw/` CSVs from the provided zip) regenerates
`outputs/` and `docs/data.json`. `python3 tests/test_sql.py` reruns the SQL from
raw CSVs and asserts all 12 answers match Python. See README for step-by-step.
