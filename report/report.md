# Zippto Night Owl — are late-night orders making or losing money?

I am Praneeth, and this is my report. I studied Zippto's night delivery
(12 AM to 4 AM) to answer one question: is Zippto making money on night
orders, or losing money?

**My answer: night orders lose money, so Zippto should keep night delivery
only where it can pay.** I suggest stopping free delivery for everyone,
charging a night fee and/or a minimum basket value, and reducing night stores
in Hyderabad and Gurugram first. Bengaluru is close to break-even. With the
current setup of 16 night stores and free delivery, Zippto loses
₹21.52 on every night order.

- My dashboard: https://kvspp79.github.io/data/
- My repository: https://github.com/kvspp79/data
- Data period: 3 Aug – 22 Nov 2026 (16 weeks). Night delivery started on
  28 Sep 2026, so I have 8 weeks and 56 nights after launch.
- Night means 00:00–04:00 IST. "Since launch" means on or after
  28 Sep 2026, 00:00 IST.
- I answered all questions using cleaned, delivered orders. My SQL is in
  `sql/answers.sql` and my Python code is in `src/build.py`. I checked that
  both give the same answers (see `tests/test_sql.py`).

## 1. Main numbers

| Metric (since launch) | Night | Day |
|---|---:|---:|
| Orders | 29,343 (16.89%) | 144,383 |
| AOV (GMV) | ₹475.08 | ₹575.30 |
| On-time % | 80.31% | 66.58% |
| Refund rate | 2.72% | 1.81% |
| Contribution / order | **-₹21.52** | **₹97.17** |
| Contribution / order (refund-adjusted) | -₹24.36 | ₹94.88 |

Night customers come back often (85.72% ordered again)
and on-time % is higher at night (80.31% vs
66.58%). But the night basket is ₹100.22
smaller, and the cost of keeping stores open all night is shared over only
32.75 orders per store per night. That is the
main reason night orders lose money.

## 2. Data quality — problems I found and fixed (M1)

First I checked the raw data carefully. Here is how I reached my clean data:
340,249 raw rows → minus 3,702
duplicates → minus 900 test orders → minus
8,661 cancelled orders → minus
10,005 refund rows kept separately →
**316,981 clean delivered orders**.

| Issue | Rows affected | What I did |
|---|---:|---|
| Duplicate order rows (same order_id from app + legacy POS; identical business fields, differing only in city spelling and/or UTC-vs-IST timestamp of the same instant) | 3,702 | Keep one row per order_id (prefer app record). Exact raw-row duplicate subset: 1133 rows; exact-match dedupe alone would keep 2569 copies. |
| Timestamps in UTC (legacy_pos, Z suffix) mixed with IST (app) | 102,224 | Convert UTC to IST (+5:30) before applying the 00:00–04:00 night window. All 102,224 legacy_pos rows are UTC; all app rows are IST. |
| City spelling variants (Bombay, Bangalore, BLR, Gurgaon, Hyd, lower-case, trailing spaces) | 102,359 | Canonical city taken from the store dimension (store_id → city). 102359 raw rows (101201 after dedupe) are not spelled exactly as the canonical city. |
| Test orders (is_test=True, customer C_TEST_QA, GMV ₹1) | 900 | Excluded from all analysis. 917 raw test rows = 900 unique test orders after dedupe (17 were duplicate copies). |
| Refund rows (status REFUNDED, negative GMV, order_id with -R suffix, timestamped exactly 6h after the original order) | 10,005 | Linked to base delivered order; attributed to the original order city/night band/launch window, never counted as orders. 10,128 raw refund rows = 10,005 after dedupe; every refund links to a delivered base order. |
| Cancelled orders | 8,661 | Excluded; answers are on delivered orders only. 8,793 raw cancelled rows; 8,691 after dedupe, of which 31 are test orders counted in the test row above, leaving 8,661 in the bridge. |
| Missing delivered_minutes | 18,696 | After dedupe: only on cancelled (8,691) and refund (10,005) rows; every delivered order has a delivery time, so on-time % is complete. Raw missing count incl. duplicates: 18921. |
| Discount greater than GMV on delivered rows | 160 | All such delivered rows are ₹1 test orders; none remain after test exclusion. (Refund rows have negative GMV and zero discount, so they are not counted here.) |

Three decisions I want to explain clearly:

- **I removed duplicates by order_id, not by matching the full row.** All 3,702
  duplicate pairs have the same order details. They only differ in city
  spelling and/or in how the time is written — the same time written in UTC by
  the old POS system and in IST by the app. If I had removed only exact
  matching rows, I would have wrongly kept 2,569 copies.
- **I linked refunds to the original order.** Refund rows have a `-R` at the
  end of the order ID and come exactly 6 hours after the original order. If I
  used the refund time, night refunds would look like morning refunds. So I
  took the city, night/day band and launch period from the original order.
- **I took the city from the store list**, not from the city name typed in the
  order row, because the order rows have many spellings of the same city.

## 3. My answers to the 12 questions (M3)

| # | Question | My answer | How I calculated it |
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

My full SQL is in `sql/cleaning.sql` and `sql/answers.sql`. I calculated every
answer in Python first, then again in SQL from the raw files, and both matched
exactly. That is how I made sure my answers are correct.

## 4. Margin per order (M2)

I used the formula from the cost sheet. Net revenue = 22% × (GMV − discount)
+ delivery fee. Contribution (margin) = net revenue − rider cost for that
hour − ₹7 packaging − night store cost per order.

Night store cost = 16 stores × 56 nights × ₹2,300 = ₹2,060,800.
I shared this over 29,343 night orders, so it comes to
₹70.23 per night order. I included all 896
store-nights in this cost, even if a store had no orders on a night (in this
data every night store had at least one order every night).

For one average night order: GMV ₹475.08 → net revenue
₹113.71 → rider cost
-₹58.00 → packaging −₹7.00 → night
store cost -₹70.23 →
**contribution -₹21.52**.

Before store cost, one night order makes
+₹48.71. So night orders pay for
their own rider and packaging. The problem is the cost of keeping 16 stores
open all night when each store gets only 32.75
orders per night.

| City | Night orders | Net GMV (since launch) | Night AOV | Night margin/order | Day margin/order | Orders/store-night |
|---|---:|---:|---:|---:|---:|---:|
| Bengaluru | 10,070 | ₹32,123,772 | ₹477.32 | -₹1.77 | ₹96.98 | 44.96 |
| Gurugram | 5,239 | ₹17,017,373 | ₹471.39 | -₹50.65 | ₹97.63 | 23.39 |
| Hyderabad | 5,061 | ₹16,815,853 | ₹478.21 | -₹52.14 | ₹97.14 | 22.59 |
| Mumbai | 8,973 | ₹29,164,027 | ₹472.94 | -₹9.41 | ₹97.14 | 40.06 |

Break-even needs **47.22 orders per store
per night**, but the actual number is 32.75.
Zippto can also break even with about +₹21.52
extra fee per night order, or if night AOV reaches ₹572.90
instead of ₹475.08.

Bengaluru (-₹1.77 per order,
44.96 orders per store-night) is very close to break-even — one small fee can
fix it. Hyderabad (-₹52.14) and
Gurugram (-₹50.65) are far from
break-even, so there I suggest fewer night stores, fewer nights, or stopping
night delivery.

About refunds in margin: my main margin follows the formula given in the
brief. If I also reduce revenue for refunds, night margin becomes
-₹24.36 per order. The answer does not change —
night still loses money.

## 5. Free-delivery experiment (M4)

I counted all 42,000 assigned
users, including users who never ordered. This is important, because counting
only buyers would make free delivery look better than it really is.
Free-delivery night orders all paid ₹0 fee; control night orders all paid ₹25; day fee ₹15 in both groups.

| Group | Assigned | Conversion | Night orders/user | Orders/converter | AOV | Margin/order | Margin/user |
|---|---:|---:|---:|---:|---:|---:|---:|
| free_delivery | 21,098 | 21.53% | 0.7467 | 3.469 | ₹475.54 | -₹32.93 | -₹24.59 |
| control | 20,902 | 21.18% | 0.6501 | 3.07 | ₹474.54 | -₹8.29 | -₹5.39 |

What I found:

- Free delivery gave **+14.85%** more night orders per assigned user
  (95% CI +10.29% to +19.9%). So yes, free
  delivery really increased orders.
- But Zippto paid for those extra orders. Conversion hardly changed
  (21.53% vs 21.18%),
  so mostly the same night users ordered more often. AOV did not change, and
  margin per assigned user was worse with free delivery
  (-₹24.59 vs
  -₹5.39; even before store cost it was
  ₹27.82 vs
  ₹40.30).
- The effect became smaller every week: weekly lift was 36.57% → 27.19% → 12.05% → 14.42% → 10.19% → 12.51% → 7.47% → -0.03%. By week
  8 it was almost zero. I think people tried free delivery because it was new,
  and then stopped. It did not become a strong habit.
- I also checked that the two groups were similar before launch (past orders,
  past GMV, how long they had been users, and city mix were almost the same),
  and the delivery fees were charged correctly in both groups. So the
  comparison is fair.
- Could my conclusion be wrong? The order increase is clearly real because the
  confidence interval is fully above zero. But margin per user is clearly
  worse. The only thing I cannot measure in 8 weeks is whether these night
  users stay with Zippto for a long time and give profit later.

Extra checks (free delivery minus control, with 95% confidence intervals):
conversion +0.35 percentage points
(CI -0.43 to
+1.14, p =
0.377), so I cannot say conversion
really improved. AOV difference was ₹0.99
(CI -₹4.19 to
₹6.18, p =
0.707), so basket size did not
change. Margin per assigned user difference was
-₹19.20 (CI
-₹20.51 to
-₹17.89), and before store cost it
was -₹12.48 (CI
-₹14.16 to
-₹10.80). Orders per
converter (3.469 vs
3.07) I have shown only for information,
because it counts only people who bought.

Other definitions I checked, in case someone calculates differently:

- On-time means delivered in promised minutes or less. The promise is 15
  minutes at night and 10 minutes in the day. If I use strictly less than the
  promise, on-time becomes night
  71.66% and day
  55.62%.
- AOV in my answers is GMV per order, as asked in the question. After removing
  refunds, AOV is night ₹462.16
  and day ₹564.89.
- I linked refunds to the original order (city, night/day band and launch period). If I used the refund date instead, each city's net GMV would change by only about Rs 3k and the city ranking would stay the same.
- I charged each city's own night store cost to that city, because stores are paid city by city. With my method Hyderabad is worst. If I pooled store cost across all cities per night order, Gurugram would look worst instead.
- My main margin follows the brief formula, and I have shown the
  refund-adjusted margin also. Night store cost includes all 896 store-nights;
  0 of them had zero orders
  (minimum 10 orders), so this choice does not change my numbers here.

## 6. My dashboard (M5)

My dashboard is live at https://kvspp79.github.io/data/. Anyone can open it and use the filters for
city, hour band, week and experiment group. It has tabs for overview, margin
per order, experiment, data quality, the 12 answers and bonus work, plus a
simulator where you can change fee, basket size, rider cost and number of
stores. I made the dashboard from the same results file as this report, so
the numbers match everywhere.

## 7. Bonus work

- **Daytime halo:** I checked whether free-delivery users also started ordering
  more in the daytime. They placed +0.0392 more day
  orders per user than control (95% CI -0.0109 to
  0.0893, p = 0.125).
  This is a small positive number but it is not statistically clear, so I
  cannot say there is a real halo effect that can pay for night losses.
- **Next 4 weeks forecast:** I expect about
  3490, 3466, 3443, 3420 night
  orders per week (I have shown the range in the dashboard). I tested a few
  simple methods on past weeks and picked the one with the lowest error
  (MAPE 2.57%
  compared to 3.91%
  for just repeating last week). Night demand is slowly falling, about
  -1.37% per week.
- **City forecast + decision prediction:** I also forecast the next 4 weeks
  city by city. For each city I tested the same 4 simple methods by
  rolling-origin backtest (train on 4 or 6 weeks, predict the next 2 weeks)
  and picked the method with the lowest weekly error; then I scaled the city
  forecasts so they add up exactly to my national forecast. Weekly totals are
  easier to predict than single days, so I show both errors honestly.

| City | Method I picked | Next 4 weeks orders | 80% range | Backtest error (weekly) | Margin/order if nothing changes |
|---|---|---:|---:|---:|---:|
| Bengaluru | last-week repeat | 4,754 | 4,595–4,939 | 1.3% | -₹4.80 |
| Mumbai | 2-week day-of-week mean | 4,312 | 4,150–4,512 | 2.16% | -₹11.73 |
| Gurugram | last-week repeat | 2,405 | 2,323–2,500 | 2.82% | -₹59.43 |
| Hyderabad | 2-week day-of-week mean | 2,348 | 2,247–2,470 | 2.47% | -₹60.06 |

  Then I predicted margin per night order for the next 4 weeks under four
  decisions. For the ₹25 fee, I took the demand fall from my own experiment:
  if everyone paid the control fee, volume falls about
  3.6% on last-4-week rates (cautious
  bound 6.9% on the full experiment).
  For shrinking, I assume 85% of Hyderabad/Gurugram demand stays with the
  remaining stores (range 70–100%). Basket and rider cost stay as measured.

| Decision (next 4 weeks) | Orders | Predicted margin/order | Range | Total contribution |
|---|---:|---:|---:|---:|
| A. Do nothing (16 stores, fee mix as today) | 13,819 | **-₹25.86** | -₹28.68 to -₹22.75 | -₹357,332 |
| B. ₹25 night fee for everyone (16 stores) | 13,321 | **-₹15.22** | -₹21.03 to -₹12.00 | -₹202,803 |
| C. Shrink Hyderabad + Gurugram to 2 night stores each (12 stores) | 13,106 | **-₹10.26** | -₹15.99 to -₹7.80 | -₹134,420 |
| D. B + C combined — my recommendation | 12,634 | **₹0.96** | -₹7.39 to ₹3.51 | ₹12,172 |

  My reading: Next 4 weeks, doing nothing loses about ₹25.86 per night order. Fee alone and shrink alone improve it but stay negative; only the combined move (₹25 fee + shrink Hyderabad/Gurugram) is predicted to cross zero. The combined range still includes negative
  values, so I am not promising profit — I am saying this is the only move
  predicted to reach break-even, and it must be tested with the guardrails in
  my 30–60–90 day plan.
- **Simulator:** in the dashboard, you can change delivery fee, basket size,
  rider cost and number of night stores and immediately see margin per order,
  total contribution and break-even orders per store-night.
- **Ask the data:** in the dashboard, you can type simple questions. It answers
  only from my calculated numbers and says it does not know for other
  questions, so it will not make up numbers.

## 8. Robustness — what would have to change, and my 30–60–90 day plan

I checked how sensitive night margin is to each lever, one at a time.
Today margin is -₹21.52 per night order.

| Lever | Change I tested | Margin (bad side) | Margin (good side) | Break-even from this lever alone |
|---|---|---:|---:|---|
| Orders per store-night | ±20% volume, same 16 stores | -₹39.08 | -₹9.82 | 47.22 orders/store-night (now 32.75) |
| Night store cost | ±20% of ₹2,300/store-night | -₹35.57 | -₹7.48 | ₹1,595/store-night (30.6% lower) |
| Rider cost | ±20% of night rider cost/order | -₹33.12 | -₹9.92 | ₹36.48/order (37.1% lower) |
| Basket size (AOV) | ±10% of night AOV | -₹31.97 | -₹11.07 | AOV ₹572.90 (20.6% higher) |
| Delivery fee | ±₹10/order | -₹31.52 | -₹11.52 | avg fee ₹33.10/order (+₹21.52) |

My reading: no single realistic change fixes the night. Even 20% more
orders per store, 20% lower store cost, or ₹10 more fee per order still
leaves margin negative. Order density and store cost move margin the most,
so my plan combines a fee/minimum basket with fewer, denser night stores.

I also put a confidence interval on night margin. Resampling whole
store-nights (each one carrying its full ₹2,300 cost), margin is
-₹21.52 per order with a 95% interval of
-₹23.30 to -₹19.81. The
whole interval is below zero, so I am confident the night really loses
money — this is not just noise from a few bad orders.

Next I ranked every night store by charging each store its own
₹2,300/night. Break-even is 47.22 orders
per store-night.

| Store | City | Orders/store-night | Margin/order | My call |
|---|---|---:|---:|---|
| SHYD02 | Hyderabad | 22.14 | -₹54.05 | Shrink first |
| SHYD00 | Hyderabad | 22.5 | -₹53.82 | Shrink first |
| SGUR00 | Gurugram | 22.66 | -₹53.13 | Shrink first |
| SHYD01 | Hyderabad | 22.55 | -₹52.31 | Shrink first |
| SGUR01 | Gurugram | 23.93 | -₹50.33 | Shrink first |
| SGUR03 | Gurugram | 23.61 | -₹50.14 | Shrink first |
| SGUR02 | Gurugram | 23.36 | -₹49.11 | Shrink first |
| SHYD03 | Hyderabad | 23.18 | -₹48.53 | Shrink first |
| SMUM03 | Mumbai | 40.09 | -₹11.61 | Watch — fee/min-basket first |
| SMUM00 | Mumbai | 38.73 | -₹10.07 | Watch — fee/min-basket first |
| SMUM01 | Mumbai | 40.14 | -₹9.78 | Watch — fee/min-basket first |
| SMUM02 | Mumbai | 41.27 | -₹6.29 | Watch — fee/min-basket first |
| SBEN02 | Bengaluru | 44.54 | -₹2.75 | Watch — fee/min-basket first |
| SBEN00 | Bengaluru | 44.95 | -₹2.36 | Watch — fee/min-basket first |
| SBEN03 | Bengaluru | 44.12 | -₹2.28 | Watch — fee/min-basket first |
| SBEN01 | Bengaluru | 46.21 | ₹0.25 | Keep |

Only one store (SBEN01, Bengaluru) is above break-even. All Hyderabad and
Gurugram night stores are shrink-first — they get only about 22–24 orders
per store-night, roughly half of break-even. Mumbai and the other Bengaluru
stores are close enough that a fee or minimum basket can plausibly fix them.

**My 30–60–90 day plan.** First, my fee test design: three arms
(A: ₹25 flat night fee; B: ₹15 fee + ₹549 minimum basket; C: current pricing (control)), randomised by user
within each city, run for 4 full weeks. My main metric is contribution
margin per assigned user, counting users who never order — the same honest
denominator I used for the free-delivery experiment. With the margin/user
variation I measured, about
750 users
per arm can detect a ₹10 margin/user difference.

**Days 0–30 — stop the leak**

- End blanket free delivery; keep the ₹25 control fee as the default night fee.
- Freeze new night stores; publish the store ranking to city teams.
- Start the fee/min-basket test in Bengaluru and Mumbai only.

Guardrails: Night on-time ≥ 75%, refund rate ≤ 3.5% of GMV, conversion drop vs control < 3 pp. Stop rule: Stop an arm early if margin/user is below control after 2 weeks with the CI fully below zero.

**Days 31–60 — shrink where density cannot pay**

- Cut night hours or close the Shrink-first stores in Hyderabad and Gurugram; move their demand to the nearest kept store.
- Roll the winning fee arm to Hyderabad/Gurugram kept stores only.
- Re-measure orders/store-night weekly against the 47.22 break-even.

Guardrails: Kept stores stay ≥ 40 orders/store-night; day orders/user does not fall (halo check). Stop rule: Any kept store below 35 orders/store-night for 2 straight weeks loses night hours.

**Days 61–90 — scale only what pays**

- Expand night only in stores at/above break-even density for 4 straight weeks.
- Negotiate rider/store cost using the sensitivity table: volume density first, store cost second.
- Decide city by city: keep, shrink, or exit night, with margin/user as the score.

Guardrails: Night margin/order ≥ ₹0 in each kept city; repeat rate does not drop below 80%. Stop rule: Exit night in any city still below −₹10/order after fee + shrink actions.


## 9. Risks and limitations

- I used the costs from the given cost sheet. Rider cost is fixed per order by
  hour, and store cost is fixed per night. In real life these costs can change.
- I have only 8 weeks after launch, so I cannot fully separate the "new offer"
  effect from season effects.
- In my refund-adjusted margin I assumed Zippto loses the goods margin on
  refunded orders but keeps the delivery fee. My main margin follows the brief
  formula.
- My forecast assumes prices and stores stay the same. If Zippto adds a night
  fee, demand will change — the experiment shows people do react to the fee,
  even if the effect became smaller over time.

## 10. How to run my work again

Run `python3 src/build.py` (you need the dataset files in `data/raw/`). This
creates my results in `outputs/` and dashboard data in `docs/data.json`. Then
run `python3 tests/test_sql.py` to check that my SQL answers match my Python
answers. I have written all steps in the README.

## 11. CFO memo (M6) — 1 page

From: Praneeth

**My suggestion:** Stop free night delivery for everyone now. Keep night
delivery in Bengaluru and Mumbai with a night fee (at least
₹22) and/or a minimum basket value.
Reduce night stores or nights in Hyderabad and Gurugram first. Check again
after 4 weeks against break-even of 47.22
orders per store per night.

**Why I am suggesting this**

1. **Night orders lose money.** One night order loses
   ₹21.52, while one day order makes
   +₹97.17. Before store cost, a night order makes
   +₹48.71, but keeping 16 stores
   open for 56 nights at ₹2,300 per store-night costs
   ₹70.23 per night order because each store gets
   only 32.75 orders per night. Bengaluru is
   close to break-even (-₹1.77);
   Hyderabad (-₹52.14) and
   Gurugram (-₹50.65) are far
   from it.
2. **Free delivery increased orders but not profit.** Night orders per assigned
   user went up +14.85% (95% CI +10.29 to
   +19.9%), but margin per assigned user was
   -₹24.59 with free delivery compared to
   -₹5.39 in control. Conversion did not
   really change, and the weekly effect fell from 36.57%
   to -0.03% by week 8.
3. **No clear daytime benefit, and night demand is slowly falling.** Daytime
   orders increased by only +0.039 per user
   (p = 0.13, not clear), and night demand is
   falling about 1.37% per week. Night
   customers are loyal (85.72% repeat, on-time
   80.31%), so night delivery is worth keeping where enough
   orders come in.

**Risks:** A fee may reduce order frequency further, so Zippto should test fee
levels city by city. Closing stores may affect the delivery time promise.
Eight weeks of data cannot prove long-term customer value.

**Next step:** Implement the fee/minimum basket and Hyderabad/Gurugram store
reductions within 1 week. Success after 4 weeks means night contribution of
₹0 or more per order and at least 47.22
orders per store per night in the cities where night delivery continues.

My dashboard: https://kvspp79.github.io/data/ · My repository: https://github.com/kvspp79/data
