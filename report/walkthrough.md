# Walkthrough notes (easy English)

## 3-line summary
Zippto night delivery loses ₹21.52 per order because small baskets
(₹475.08 AOV) cannot cover rider + keeping 16 stores open all night.
Free delivery lifted night orders +14.85%, but margin per user got worse and the
lift decayed to ~0 by week 8. Keep night only where density pays (Bengaluru first),
charge a night fee/minimum basket, and shrink Hyderabad & Gurugram night stores.

## Likely questions
**How did you clean duplicates?** Same order_id appears twice — once from app, once
from legacy POS. Business fields are identical; only city spelling and timestamp
format differ (UTC vs IST of the same instant). I kept one per order_id: removed
3,702. Exact-match dedupe would miss most of them.

**Timezone?** legacy_pos rows end with Z = UTC, 102,224 rows. I converted
+5:30 to IST before applying the 00:00–04:00 night rule. Example: 20:30 UTC = 02:00 IST = night.

**Refunds?** Separate negative rows with `-R` in the ID, 6 hours after the order.
I linked them back to the original order, so a 1 AM order refunded at 7 AM still
counts as a night refund. Night refund rate 2.72%, day 1.81%.

**Margin formula?** Net revenue = 22% × (GMV − discount) + delivery fee. Minus rider
(₹58 at night), packaging ₹7, and night-store cost: 16 stores × 56 nights × ₹2,300
÷ 29,343 night orders = ₹70.23/order. Result: night
-₹21.52, day +₹97.17. Break-even is
47.22 orders/store-night; actual is 32.75.

**Could the experiment be wrong?** Randomisation is balanced (pre-launch behaviour
almost identical), fees complied perfectly, lift CI is +10.29% to
+19.9% so orders really rose. But margin/user fell and lift decayed
weekly 36.57% → 27.19% → 12.05% → 14.42% → 10.19% → 12.51% → 7.47% → -0.03% — so free delivery is not profitable or durable. Caveat: 8 weeks
cannot measure long-term retention.

**Forecast?** Backtested on the last 2 weeks; chosen model MAPE
2.57%.
Trend is -1.37%/week. Intervals are shown; it assumes no price changes.

**Why is Hyderabad worst, not Gurugram?** Each city carries its own night-store
cost: Hyderabad spreads 4 stores × 56 nights × ₹2,300 over only 5,061 night
orders (₹101.80/order), Gurugram over 5,239 (₹98.34). If store cost were pooled
nationally per order, Gurugram would look worst — but the cost is incurred
city by city, so city allocation is the decision-relevant view.

**Is night service really better?** On-time is 80.31% night vs 66.58% day, but
the promise is easier at night (15 min vs 10 min). I report it as asked and
flag the different promise instead of claiming better operations.

**What if refunds count in margin?** Headline follows the brief formula.
Refund-adjusted night margin is -₹24.36/order — worse, same decision.

**Why repeat rate so high?** 85.72% is 7,687 of 8,968 night customers with 2+
night orders in 8 weeks. It is a loyal niche, but loyalty at a loss per order
does not pay the store cost.

## 3-minute demo script
1. Hero + KPIs: night margin vs day margin. 2. City chart: Bengaluru vs Hyderabad.
3. Experiment: lift up, margin/user down, novelty decay. 4. Simulator: add ₹22 fee
or cut stores → break-even. 5. 12 answers + data-quality ledger.
