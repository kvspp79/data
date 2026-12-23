#!/usr/bin/env python3
"""Write my report, CFO memo, AI judgment note, walkthrough notes, submission
file, HTML report and PDF from outputs/results.json."""
import json, html
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
R = json.loads((ROOT / 'outputs' / 'results.json').read_text())
A, K, E, B = R['answers'], R['kpis'], R['experiment'], R['breakeven']
REP = ROOT / 'report'; REP.mkdir(exist_ok=True)
DASH = 'https://kvspp79.github.io/data/'
REPO = 'https://github.com/kvspp79/data'
def inr(x, dec=2):
    return f"-₹{abs(x):,.{dec}f}" if x < 0 else f"₹{x:,.{dec}f}"

answers_md = '\n'.join(
    f"| {a['n']} | {a['question']} | **{a['answer']}** | {a['detail']} |" for a in R['answers_table'])
dq_md = '\n'.join(f"| {d['issue']} | {d['rows']:,} | {d['fix']} |" for d in R['dq'])
city_md = '\n'.join(
    f"| {c['city']} | {c['night_orders']:,} | {inr(c['net_gmv'],0)} | {inr(c['night_aov'])} | "
    f"{inr(c['night_margin_per_order'])} | {inr(c['day_margin_per_order'])} | {c['night_orders_per_store_night']} |"
    for c in R['city'])
exp_md = '\n'.join(
    f"| {g['group']} | {g['assigned_users']:,} | {g['conversion_pct']}% | {g['night_orders_per_user']} | "
    f"{g['orders_per_converter']} | {inr(g['aov'])} | {inr(g['margin_per_order'])} | {inr(g['margin_per_user'])} |"
    for g in E['groups'])
weekly_exp = ' → '.join(f"{w['lift_pct']}%" for w in E['weekly'])
RB = R['robustness']
tornado_md = '\n'.join(
    f"| {t['lever']} | {t['change']} | {inr(t['margin_adverse'])} | {inr(t['margin_favourable'])} | {t['breakeven_alone']} |"
    for t in RB['tornado'])
store_md = '\n'.join(
    f"| {x['store_id']} | {x['city']} | {x['orders_per_store_night']} | {inr(x['margin_per_order'])} | {x['action']} |"
    for x in RB['store_ranking'])
P = R['prediction']
_model_name = {'trend_dow': 'trend + day-of-week', 'naive_last_week': 'last-week repeat',
               'dow_mean_2wk': '2-week day-of-week mean', 'ensemble_trend_naive': 'trend/naive ensemble'}
city_fc_md = '\n'.join(
    f"| {c['city']} | {_model_name[c['chosen_model']]} | {c['next_4wk_orders']:,} | "
    f"{c['next_4wk_low']:,}–{c['next_4wk_high']:,} | {c['backtest_weekly_mape_pct']}% | "
    f"{inr(c['do_nothing_margin_per_order'])} |" for c in P['city_forecast'])
scen_md = '\n'.join(
    f"| {x['scenario']} | {x['orders_4wk']:,} | **{inr(x['margin_per_order'])}** | "
    f"{inr(x['margin_range_low'])} to {inr(x['margin_range_high'])} | {inr(x['total_contribution_4wk'],0)} |"
    for x in P['scenarios'])
playbook_md = '\n'.join(
    f"**{ph['phase']}**\n\n" + '\n'.join(f"- {a}" for a in ph['actions']) +
    f"\n\nGuardrails: {ph['guardrails']} Stop rule: {ph['kill_criteria']}\n"
    for ph in RB['playbook']['phases'])

memo = f"""# CFO memo — Zippto Night Owl (1 page)

From: Praneeth

**My suggestion:** Stop free night delivery for everyone now. Keep night
delivery in Bengaluru and Mumbai with a night fee (at least
{inr(B['fee_needed_per_night_order'],0)}) and/or a minimum basket value.
Reduce night stores or nights in Hyderabad and Gurugram first. Check again
after 4 weeks against break-even of {B['breakeven_orders_per_store_night']}
orders per store per night.

**Why I am suggesting this**

1. **Night orders lose money.** One night order loses
   {inr(-K['night_margin_per_order'])}, while one day order makes
   +{inr(K['day_margin_per_order'])}. Before store cost, a night order makes
   +{inr(B['variable_contribution_per_night_order'])}, but keeping 16 stores
   open for 56 nights at ₹2,300 per store-night costs
   {inr(B['alloc_per_night_order'])} per night order because each store gets
   only {B['actual_orders_per_store_night']} orders per night. Bengaluru is
   close to break-even ({inr(A['q7_worst_city']['all_cities']['Bengaluru'])});
   Hyderabad ({inr(A['q7_worst_city']['all_cities']['Hyderabad'])}) and
   Gurugram ({inr(A['q7_worst_city']['all_cities']['Gurugram'])}) are far
   from it.
2. **Free delivery increased orders but not profit.** Night orders per assigned
   user went up +{E['lift_pct']}% (95% CI +{E['lift_ci_low_pct']} to
   +{E['lift_ci_high_pct']}%), but margin per assigned user was
   {inr(E['groups'][0]['margin_per_user'])} with free delivery compared to
   {inr(E['groups'][1]['margin_per_user'])} in control. Conversion did not
   really change, and the weekly effect fell from {E['weekly'][0]['lift_pct']}%
   to {E['weekly'][-1]['lift_pct']}% by week 8.
3. **No clear daytime benefit, and night demand is slowly falling.** Daytime
   orders increased by only {R['halo']['rows'][2]['diff']:+.3f} per user
   (p = {R['halo']['rows'][2]['p_value']:.2f}, not clear), and night demand is
   falling about {-R['forecast']['trend_pct_per_week']}% per week. Night
   customers are loyal ({K['night_repeat_rate_pct']}% repeat, on-time
   {K['night_ontime_pct']}%), so night delivery is worth keeping where enough
   orders come in.

**Risks:** A fee may reduce order frequency further, so Zippto should test fee
levels city by city. Closing stores may affect the delivery time promise.
Eight weeks of data cannot prove long-term customer value.

**Next step:** Implement the fee/minimum basket and Hyderabad/Gurugram store
reductions within 1 week. Success after 4 weeks means night contribution of
₹0 or more per order and at least {B['breakeven_orders_per_store_night']}
orders per store per night in the cities where night delivery continues.

My dashboard: {DASH} · My repository: {REPO}
"""

report = f"""# Zippto Night Owl — are late-night orders making or losing money?

I am Praneeth, and this is my report. I studied Zippto's night delivery
(12 AM to 4 AM) to answer one question: is Zippto making money on night
orders, or losing money?

**My answer: night orders lose money, so Zippto should keep night delivery
only where it can pay.** I suggest stopping free delivery for everyone,
charging a night fee and/or a minimum basket value, and reducing night stores
in Hyderabad and Gurugram first. Bengaluru is close to break-even. With the
current setup of 16 night stores and free delivery, Zippto loses
{inr(-K['night_margin_per_order'])} on every night order.

- My dashboard: {DASH}
- My repository: {REPO}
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
| Orders | {K['night_orders']:,} ({K['night_share_pct']}%) | {K['day_orders']:,} |
| AOV (GMV) | {inr(K['night_aov'])} | {inr(K['day_aov'])} |
| On-time % | {K['night_ontime_pct']}% | {K['day_ontime_pct']}% |
| Refund rate | {K['night_refund_rate_pct']}% | {K['day_refund_rate_pct']}% |
| Contribution / order | **{inr(K['night_margin_per_order'])}** | **{inr(K['day_margin_per_order'])}** |
| Contribution / order (refund-adjusted) | {inr(K['night_margin_refund_adj'])} | {inr(A['q6_margin_per_order']['day']['refund_adjusted'])} |

Night customers come back often ({K['night_repeat_rate_pct']}% ordered again)
and on-time % is higher at night ({K['night_ontime_pct']}% vs
{K['day_ontime_pct']}%). But the night basket is {inr(K['day_aov']-K['night_aov'])}
smaller, and the cost of keeping stores open all night is shared over only
{B['actual_orders_per_store_night']} orders per store per night. That is the
main reason night orders lose money.

## 2. Data quality — problems I found and fixed (M1)

First I checked the raw data carefully. Here is how I reached my clean data:
{R['bridge']['raw_rows']:,} raw rows → minus {R['bridge']['duplicates_removed']:,}
duplicates → minus {R['bridge']['test_orders_removed']:,} test orders → minus
{R['bridge']['cancelled_removed']:,} cancelled orders → minus
{R['bridge']['refund_rows_separated']:,} refund rows kept separately →
**{R['bridge']['clean_delivered']:,} clean delivered orders**.

| Issue | Rows affected | What I did |
|---|---:|---|
{dq_md}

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
{answers_md}

My full SQL is in `sql/cleaning.sql` and `sql/answers.sql`. I calculated every
answer in Python first, then again in SQL from the raw files, and both matched
exactly. That is how I made sure my answers are correct.

## 4. Margin per order (M2)

I used the formula from the cost sheet. Net revenue = 22% × (GMV − discount)
+ delivery fee. Contribution (margin) = net revenue − rider cost for that
hour − ₹7 packaging − night store cost per order.

Night store cost = 16 stores × 56 nights × ₹2,300 = {inr(B['store_cost_total'],0)}.
I shared this over {K['night_orders']:,} night orders, so it comes to
{inr(B['alloc_per_night_order'])} per night order. I included all 896
store-nights in this cost, even if a store had no orders on a night (in this
data every night store had at least one order every night).

For one average night order: GMV {inr(K['night_aov'])} → net revenue
{inr(R['margin_waterfall']['night'][2]['value'])} → rider cost
{inr(R['margin_waterfall']['night'][3]['value'])} → packaging −₹7.00 → night
store cost {inr(R['margin_waterfall']['night'][5]['value'])} →
**contribution {inr(K['night_margin_per_order'])}**.

Before store cost, one night order makes
+{inr(B['variable_contribution_per_night_order'])}. So night orders pay for
their own rider and packaging. The problem is the cost of keeping 16 stores
open all night when each store gets only {B['actual_orders_per_store_night']}
orders per night.

| City | Night orders | Net GMV (since launch) | Night AOV | Night margin/order | Day margin/order | Orders/store-night |
|---|---:|---:|---:|---:|---:|---:|
{city_md}

Break-even needs **{B['breakeven_orders_per_store_night']} orders per store
per night**, but the actual number is {B['actual_orders_per_store_night']}.
Zippto can also break even with about +{inr(B['fee_needed_per_night_order'])}
extra fee per night order, or if night AOV reaches {inr(B['aov_needed'])}
instead of {inr(K['night_aov'])}.

Bengaluru ({inr(A['q7_worst_city']['all_cities']['Bengaluru'])} per order,
44.96 orders per store-night) is very close to break-even — one small fee can
fix it. Hyderabad ({inr(A['q7_worst_city']['all_cities']['Hyderabad'])}) and
Gurugram ({inr(A['q7_worst_city']['all_cities']['Gurugram'])}) are far from
break-even, so there I suggest fewer night stores, fewer nights, or stopping
night delivery.

About refunds in margin: my main margin follows the formula given in the
brief. If I also reduce revenue for refunds, night margin becomes
{inr(K['night_margin_refund_adj'])} per order. The answer does not change —
night still loses money.

## 5. Free-delivery experiment (M4)

I counted all {sum(g['assigned_users'] for g in E['groups']):,} assigned
users, including users who never ordered. This is important, because counting
only buyers would make free delivery look better than it really is.
{E['fee_compliance']}

| Group | Assigned | Conversion | Night orders/user | Orders/converter | AOV | Margin/order | Margin/user |
|---|---:|---:|---:|---:|---:|---:|---:|
{exp_md}

What I found:

- Free delivery gave **+{E['lift_pct']}%** more night orders per assigned user
  (95% CI +{E['lift_ci_low_pct']}% to +{E['lift_ci_high_pct']}%). So yes, free
  delivery really increased orders.
- But Zippto paid for those extra orders. Conversion hardly changed
  ({E['groups'][0]['conversion_pct']}% vs {E['groups'][1]['conversion_pct']}%),
  so mostly the same night users ordered more often. AOV did not change, and
  margin per assigned user was worse with free delivery
  ({inr(E['groups'][0]['margin_per_user'])} vs
  {inr(E['groups'][1]['margin_per_user'])}; even before store cost it was
  {inr(E['groups'][0]['variable_margin_per_user'])} vs
  {inr(E['groups'][1]['variable_margin_per_user'])}).
- The effect became smaller every week: weekly lift was {weekly_exp}. By week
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
conversion {E['effects']['conversion_pp']['diff']:+.2f} percentage points
(CI {E['effects']['conversion_pp']['ci_low']:+.2f} to
{E['effects']['conversion_pp']['ci_high']:+.2f}, p =
{E['effects']['conversion_pp']['p_value']:.3f}), so I cannot say conversion
really improved. AOV difference was {inr(E['effects']['aov_per_order']['diff'])}
(CI {inr(E['effects']['aov_per_order']['ci_low'])} to
{inr(E['effects']['aov_per_order']['ci_high'])}, p =
{E['effects']['aov_per_order']['p_value']:.3f}), so basket size did not
change. Margin per assigned user difference was
{inr(E['effects']['margin_per_user']['diff'])} (CI
{inr(E['effects']['margin_per_user']['ci_low'])} to
{inr(E['effects']['margin_per_user']['ci_high'])}), and before store cost it
was {inr(E['effects']['variable_margin_per_user']['diff'])} (CI
{inr(E['effects']['variable_margin_per_user']['ci_low'])} to
{inr(E['effects']['variable_margin_per_user']['ci_high'])}). Orders per
converter ({E['groups'][0]['orders_per_converter']} vs
{E['groups'][1]['orders_per_converter']}) I have shown only for information,
because it counts only people who bought.

Other definitions I checked, in case someone calculates differently:

- On-time means delivered in promised minutes or less. The promise is 15
  minutes at night and 10 minutes in the day. If I use strictly less than the
  promise, on-time becomes night
  {R['sensitivity']['ontime_strict_less_than_pct']['night']}% and day
  {R['sensitivity']['ontime_strict_less_than_pct']['day']}%.
- AOV in my answers is GMV per order, as asked in the question. After removing
  refunds, AOV is night {inr(R['sensitivity']['aov_net_of_refunds']['night'])}
  and day {inr(R['sensitivity']['aov_net_of_refunds']['day'])}.
- I linked refunds to the original order (city, night/day band and launch period). If I used the refund date instead, each city's net GMV would change by only about Rs 3k and the city ranking would stay the same.
- I charged each city's own night store cost to that city, because stores are paid city by city. With my method Hyderabad is worst. If I pooled store cost across all cities per night order, Gurugram would look worst instead.
- My main margin follows the brief formula, and I have shown the
  refund-adjusted margin also. Night store cost includes all 896 store-nights;
  {R['sensitivity']['store_nights_with_zero_orders']} of them had zero orders
  (minimum 10 orders), so this choice does not change my numbers here.

## 6. My dashboard (M5)

My dashboard is live at {DASH}. Anyone can open it and use the filters for
city, hour band, week and experiment group. It has tabs for overview, margin
per order, experiment, data quality, the 12 answers and bonus work, plus a
simulator where you can change fee, basket size, rider cost and number of
stores. I made the dashboard from the same results file as this report, so
the numbers match everywhere.

## 7. Bonus work

- **Daytime halo:** I checked whether free-delivery users also started ordering
  more in the daytime. They placed {R['halo']['rows'][2]['diff']:+.4f} more day
  orders per user than control (95% CI {R['halo']['rows'][2]['ci_low']} to
  {R['halo']['rows'][2]['ci_high']}, p = {R['halo']['rows'][2]['p_value']:.3f}).
  This is a small positive number but it is not statistically clear, so I
  cannot say there is a real halo effect that can pay for night losses.
- **Next 4 weeks forecast:** I expect about
  {', '.join(str(f['forecast']) for f in R['forecast']['series'][-4:])} night
  orders per week (I have shown the range in the dashboard). I tested a few
  simple methods on past weeks and picked the one with the lowest error
  (MAPE {R['forecast']['backtest']['candidates_mape_pct'][R['forecast']['backtest']['chosen_model']]}%
  compared to {R['forecast']['backtest']['candidates_mape_pct']['naive_last_week']}%
  for just repeating last week). Night demand is slowly falling, about
  {R['forecast']['trend_pct_per_week']}% per week.
- **City forecast + decision prediction:** I also forecast the next 4 weeks
  city by city. For each city I tested the same 4 simple methods by
  rolling-origin backtest (train on 4 or 6 weeks, predict the next 2 weeks)
  and picked the method with the lowest weekly error; then I scaled the city
  forecasts so they add up exactly to my national forecast. Weekly totals are
  easier to predict than single days, so I show both errors honestly.

| City | Method I picked | Next 4 weeks orders | 80% range | Backtest error (weekly) | Margin/order if nothing changes |
|---|---|---:|---:|---:|---:|
{city_fc_md}

  Then I predicted margin per night order for the next 4 weeks under four
  decisions. For the ₹25 fee, I took the demand fall from my own experiment:
  if everyone paid the control fee, volume falls about
  {(1-P['fee_demand_factor_central'])*100:.1f}% on last-4-week rates (cautious
  bound {(1-P['fee_demand_factor_cautious'])*100:.1f}% on the full experiment).
  For shrinking, I assume 85% of Hyderabad/Gurugram demand stays with the
  remaining stores (range 70–100%). Basket and rider cost stay as measured.

| Decision (next 4 weeks) | Orders | Predicted margin/order | Range | Total contribution |
|---|---:|---:|---:|---:|
{scen_md}

  My reading: {P['headline']} The combined range still includes negative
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
Today margin is {inr(RB['base_margin_per_order'])} per night order.

| Lever | Change I tested | Margin (bad side) | Margin (good side) | Break-even from this lever alone |
|---|---|---:|---:|---|
{tornado_md}

My reading: no single realistic change fixes the night. Even 20% more
orders per store, 20% lower store cost, or ₹10 more fee per order still
leaves margin negative. Order density and store cost move margin the most,
so my plan combines a fee/minimum basket with fewer, denser night stores.

I also put a confidence interval on night margin. Resampling whole
store-nights (each one carrying its full ₹2,300 cost), margin is
{inr(RB['margin_ci']['estimate'])} per order with a 95% interval of
{inr(RB['margin_ci']['ci_low'])} to {inr(RB['margin_ci']['ci_high'])}. The
whole interval is below zero, so I am confident the night really loses
money — this is not just noise from a few bad orders.

Next I ranked every night store by charging each store its own
₹2,300/night. Break-even is {B['breakeven_orders_per_store_night']} orders
per store-night.

| Store | City | Orders/store-night | Margin/order | My call |
|---|---|---:|---:|---|
{store_md}

Only one store (SBEN01, Bengaluru) is above break-even. All Hyderabad and
Gurugram night stores are shrink-first — they get only about 22–24 orders
per store-night, roughly half of break-even. Mumbai and the other Bengaluru
stores are close enough that a fee or minimum basket can plausibly fix them.

**My 30–60–90 day plan.** First, my fee test design: three arms
({'; '.join(RB['playbook']['test_design']['arms'])}), randomised by user
within each city, run for 4 full weeks. My main metric is contribution
margin per assigned user, counting users who never order — the same honest
denominator I used for the free-delivery experiment. With the margin/user
variation I measured, about
{RB['playbook']['test_design']['users_per_arm_for_rs10_margin_user']:,} users
per arm can detect a ₹10 margin/user difference.

{playbook_md}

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

{memo.split(chr(10),1)[1].strip()}
"""
(REP / 'report.md').write_text(report)

(REP / 'cfo-memo.md').write_text(memo)

ai = f"""# AI judgment — where I used AI, how I checked it, and where it was wrong

## Where I used AI

- I used AI to help me write the cleaning and analysis code, the SQL for the
  12 questions, the experiment calculations, the dashboard code, and to plan
  the structure of my report.
- I also used it to go through the raw data in an organised way — order
  status, source, city names, test orders, duplicates, refunds and timestamps
  — before I started calculating answers.

## How I checked the numbers

- **SQL vs Python:** I calculated all 12 answers in Python (`src/build.py`) and
  again in SQL from the raw files (`sql/cleaning.sql`, `sql/answers.sql`).
  `tests/test_sql.py` checks that they match, and they do.
- **Row count check:** {R['bridge']['raw_rows']:,} raw rows =
  {R['bridge']['clean_delivered']:,} clean delivered +
  {R['bridge']['duplicates_removed']:,} duplicates +
  {R['bridge']['test_orders_removed']:,} test +
  {R['bridge']['cancelled_removed']:,} cancelled +
  {R['bridge']['refund_rows_separated']:,} refund rows.
- **Correct denominators:** for the experiment I counted all assigned users,
  including users with zero orders. For repeat rate I counted night customers.
  For refund rate I used GMV of the original order's band.
- **Timezone check:** duplicate order pairs show the same time written in UTC
  and IST, which confirmed that legacy POS rows are in UTC and app rows are in
  IST.
- **Experiment checks:** I checked that both groups were similar before launch
  and that fees were charged correctly (free group ₹0, control ₹25 at night)
  before I trusted the experiment result.

## One place AI was wrong, and how I caught it

In my first check, I joined refund rows to delivered orders using order_id
directly and found **zero** matching refunds. That would have made refunds
look like nil in net GMV. When I looked at the refund rows myself, I saw the
IDs have a `-R` at the end (for example `O0306630-R`) and they come exactly
6 hours after the original order. So I fixed it: remove the `-R`, link the
refund to the original order, and take city, night/day band and launch period
from the original order.

One more near-miss: removing only exact duplicate rows finds 1,133 duplicates,
but the correct number is {A['q10_duplicates_removed']:,}, because the app copy
and legacy POS copy of the same order differ in city spelling and time format.
I caught both problems by checking the raw data myself instead of trusting the
first query.

In a later check I also found three small mistakes and fixed them: an
exact-duplicate count calculated after converting numbers (2,155 instead of
the correct 1,133), city-variant rows undercounted because of case-insensitive
comparison (77,694 instead of 102,359), and the HTML report showing raw
Markdown. I fixed and re-tested all three before submission.

## Decisions I took myself

I decided the duplicate definition, how to link refunds, which margin formula
to show as the main answer, counting all assigned users in the experiment, and
my final keep/reduce recommendation. I took these decisions from the brief,
the cost sheet and the numbers I found. AI helped me implement and check them,
but the decisions are mine.
"""
(REP / 'ai-judgment.md').write_text(ai)

walk = f"""# My walkthrough notes (easy English)

## My 3-line summary

Zippto night delivery loses {inr(-K['night_margin_per_order'])} per order
because night baskets are small ({inr(K['night_aov'])} AOV) and cannot cover
the rider cost plus keeping 16 stores open all night. Free delivery increased
night orders by +{E['lift_pct']}%, but margin per user became worse and the
effect became almost zero by week 8. So I suggest keeping night delivery only
where enough orders come in (Bengaluru first), charging a night fee or minimum
basket, and reducing night stores in Hyderabad and Gurugram.

## Questions I may get, and my answers

**How did you clean duplicates?** The same order_id comes twice — once from
the app and once from the old POS system. Order details are the same; only
city spelling and time format differ (UTC vs IST for the same time). I kept
one row per order_id and removed {A['q10_duplicates_removed']:,}. Removing
only exact matching rows would miss most duplicates.

**What did you do about time zones?** Legacy POS rows end with Z, which means
UTC. There were {A['q11_utc_rows']:,} such rows. I converted them to IST by
adding 5 hours 30 minutes before applying the 00:00–04:00 night rule.
Example: 20:30 UTC = 02:00 IST, so it is a night order.

**What did you do about refunds?** Refunds are separate negative rows with
`-R` in the ID, coming 6 hours after the order. I linked them back to the
original order, so a 1 AM order refunded at 7 AM still counts as a night
refund. Night refund rate is {K['night_refund_rate_pct']}% and day is
{K['day_refund_rate_pct']}%.

**What is your margin formula?** Net revenue = 22% × (GMV − discount) +
delivery fee. From that I subtract rider cost (₹58 at night), packaging ₹7,
and night store cost: 16 stores × 56 nights × ₹2,300 ÷
{K['night_orders']:,} night orders = {inr(B['alloc_per_night_order'])} per
order. Final result: night {inr(K['night_margin_per_order'])}, day
+{inr(K['day_margin_per_order'])}. Break-even is
{B['breakeven_orders_per_store_night']} orders per store per night; actual is
{B['actual_orders_per_store_night']}.

**Could the experiment result be wrong?** Both groups were similar before
launch and fees were charged correctly, and the lift confidence interval
(+{E['lift_ci_low_pct']}% to +{E['lift_ci_high_pct']}%) shows orders really
increased. But margin per user became worse and weekly lift fell
({weekly_exp}), so free delivery is not profitable and the effect did not
last. One limitation: 8 weeks cannot show long-term customer retention.

**How did you forecast?** I tested my methods on past weeks first. The method
I picked had MAPE
{R['forecast']['backtest']['candidates_mape_pct'][R['forecast']['backtest']['chosen_model']]}%.
Demand trend is {R['forecast']['trend_pct_per_week']}% per week. I also
forecast each city separately with rolling-origin backtests and predicted
margin under four decisions: do nothing, ₹25 fee, shrink Hyderabad/Gurugram,
and both together. Only the combined move is predicted to cross zero, and I
show the range and assumptions in the Bonus tab.

**Why is Hyderabad worst, not Gurugram?** Each city pays for its own night
stores. Hyderabad shares 4 stores × 56 nights × ₹2,300 over only 5,061 night
orders (₹101.80 per order). Gurugram shares the same store cost over 5,239
orders (₹98.34 per order). If I pooled store cost across all cities, Gurugram
would look worst, but stores are paid city by city, so my city-wise method is
the right way to decide.

**Is night service really better?** On-time is 80.31% at night and 66.58% in
the day, but the promise is easier at night (15 minutes vs 10 minutes). I
reported the numbers as asked and clearly mentioned the different promise
instead of claiming night operations are better.

**What if refunds are included in margin?** My main margin follows the brief
formula. If refunds are included, night margin is -₹24.36 per order. It
becomes worse, and my decision stays the same.

**Why is repeat rate so high?** 85.72% means 7,687 of 8,968 night customers
ordered 2 or more times in 8 weeks. Night customers are loyal, but loyalty
alone does not pay the store cost when every order loses money.

## How I will demo my dashboard (3 minutes)

1. First I will show the top numbers: night margin vs day margin.
2. Then the city chart: Bengaluru close to break-even, Hyderabad far below.
3. Then the experiment tab: orders went up, margin per user went down, and
   the effect faded week by week.
4. Then the simulator: I will add about ₹22 fee, and also reduce stores, to
   show how night can reach break-even.
5. Finally the 12 answers tab and data quality tab, to show my answers and
   how I cleaned the data.
"""
(REP / 'walkthrough.md').write_text(walk)

submission = f"""# My submission

- Repository (public): {REPO}
- Live dashboard: {DASH}
- Report (HTML): {DASH}report.html
- Report (PDF): {DASH}report.pdf
- CFO memo: section 11 of my report ({DASH}report.html), standalone copy at {REPO}/blob/main/report/cfo-memo.md
- AI judgment note: {REPO}/blob/main/report/ai-judgment.md
- SQL: {REPO}/blob/main/sql/answers.sql · Notebook: {REPO}/blob/main/notebook/analysis.ipynb

## What I built (3 lines)

I cleaned the data, answered all 12 questions in Python and SQL and checked
that both match, using 316,981 clean delivered orders. I made a live dashboard
with city, hour, week and experiment group filters, a simulator, forecast,
daytime halo check and ask-the-data box. My finding is that night orders lose
{inr(-K['night_margin_per_order'])} per order and free delivery increased
orders only for a short time while making margin worse, so Zippto should keep
night delivery only where enough orders come in, charge a fee or minimum
basket, and reduce Hyderabad and Gurugram night stores first.
"""
(REP / 'submission.md').write_text(submission)

# printable HTML report: small Markdown -> HTML renderer (headings, tables,
# lists, bold, code, links) so the public report page is properly formatted.
import re
def md_inline(t):
    t = html.escape(t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'(https?://[^\s<]+)', r'<a href="\1">\1</a>', t)
    return t
def md_to_html(md):
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('|') and i + 1 < len(lines) and re.match(r'^\|[\s:|-]+\|$', lines[i + 1]):
            head = [c.strip() for c in line.strip('|').split('|')]
            i += 2; body = []
            while i < len(lines) and lines[i].startswith('|'):
                body.append([c.strip() for c in lines[i].strip('|').split('|')]); i += 1
            out.append('<div class="table-scroll"><table><thead><tr>' +
                       ''.join(f'<th>{md_inline(c)}</th>' for c in head) + '</tr></thead><tbody>' +
                       ''.join('<tr>' + ''.join(f'<td>{md_inline(c)}</td>' for c in r) + '</tr>' for r in body) +
                       '</tbody></table></div>')
            continue
        m = re.match(r'^(#{1,3})\s+(.*)', line)
        if m:
            lvl = len(m.group(1)); out.append(f'<h{lvl}>{md_inline(m.group(2))}</h{lvl}>'); i += 1; continue
        if line.startswith('- '):
            items = []
            while i < len(lines) and (lines[i].startswith('- ') or lines[i].startswith('  ')):
                if lines[i].startswith('- '): items.append(lines[i][2:])
                elif items: items[-1] += ' ' + lines[i].strip()
                i += 1
            out.append('<ul>' + ''.join(f'<li>{md_inline(x)}</li>' for x in items) + '</ul>')
            continue
        if not line.strip():
            i += 1; continue
        para = [line.strip()]; i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(('#', '- ', '|')):
            para.append(lines[i].strip()); i += 1
        out.append(f'<p>{md_inline(" ".join(para))}</p>')
    return '\n'.join(out)
body = md_to_html(report)
(ROOT / 'docs' / 'report.html').write_text(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Zippto Night Owl — Report</title>
<style>body{{font-family:Georgia,serif;max-width:880px;margin:40px auto;padding:0 20px;color:#2E151B;line-height:1.55;background:#FBF7F4}}
h1,h2,h3{{font-family:-apple-system,'Segoe UI',Roboto,sans-serif;color:#1C3334;line-height:1.25}}
a{{color:#376E6F}} code{{background:#F4EDE9;padding:.05em .35em;border-radius:5px;font-size:.88em}}
.table-scroll{{overflow-x:auto;margin:14px 0}} table{{border-collapse:collapse;width:100%;font-size:.9rem}}
th,td{{border-bottom:1px solid #E7DAD4;padding:8px 10px;text-align:left;vertical-align:top}}
thead th{{border-bottom:2px solid #DA7B93}} @media print{{body{{margin:0;background:#fff}}}}</style></head>
<body><p><a href="./">← Dashboard</a> · <a href="report.pdf">PDF</a></p>{body}</body></html>""")

# PDF via fpdf2 if available (CI installs it; local may use /tmp/pylibs).
# Tables are drawn as real ruled tables with wrapped cells and a shaded
# header row, sized by content, instead of spaced monospace text.
try:
    import sys
    sys.path.insert(0, '/tmp/pylibs')
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos
    pdf = FPDF(); pdf.set_auto_page_break(True, 15); pdf.add_page()
    pdf.set_margins(12, 12, 12)
    pdf.set_font('helvetica', 'B', 16)
    pdf.multi_cell(0, 8, 'Zippto Night Owl - Report', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    text = report.replace('₹', 'Rs ').replace('—', '-').replace('–', '-').replace('×', 'x').replace('÷', '/')
    text = text.replace('**', '').replace('`', '')
    text = text.encode('latin-1', 'replace').decode('latin-1')
    import textwrap
    lines = text.splitlines(); i = 0
    while i < len(lines):
        line = lines[i]
        # --- markdown table -> ruled PDF table ---
        if line.startswith('|') and i + 1 < len(lines) and re.match(r'^\|[\s:|-]+\|$', lines[i + 1]):
            rows = [[c.strip() for c in line.strip('|').split('|')]]
            i += 2
            while i < len(lines) and lines[i].startswith('|'):
                rows.append([c.strip() for c in lines[i].strip('|').split('|')]); i += 1
            ncol = max(len(r) for r in rows)
            rows = [r + [''] * (ncol - len(r)) for r in rows]
            # column widths from longest cell, capped so text columns wrap
            weights = []
            for c in range(ncol):
                longest = max(len(r[c]) for r in rows)
                weights.append(min(max(longest, 6), 42))
            total_w = sum(weights)
            widths = tuple(max(7, round(100 * w / total_w)) for w in weights)
            pdf.ln(2); pdf.set_font('helvetica', '', 8)
            with pdf.table(col_widths=widths, text_align='LEFT', line_height=4.6) as table:
                for ri, r in enumerate(rows):
                    row = table.row()
                    for cell in r:
                        row.cell(cell)
            pdf.ln(3); pdf.set_font('helvetica', '', 10)
            continue
        i += 1
        if line.startswith('#'):
            pdf.ln(2); pdf.set_font('helvetica', 'B', 12.5)
            pdf.multi_cell(0, 7, line.lstrip('# '), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font('helvetica', '', 10)
        elif line.strip():
            pdf.set_font('helvetica', '', 10)
            pdf.multi_cell(0, 5.5, line.strip(), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        else:
            pdf.ln(2.5)
    pdf.output(str(ROOT / 'report' / 'report.pdf'))
    # Pages serves docs/ directly, so keep a copy beside report.html
    import shutil; shutil.copyfile(ROOT / 'report' / 'report.pdf', ROOT / 'docs' / 'report.pdf')
    print('PDF written')
except Exception as e:
    print('PDF skipped:', e)
print('report files written')
