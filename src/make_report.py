#!/usr/bin/env python3
"""Generate report/memo/AI-log/walkthrough/HTML/PDF from outputs/results.json."""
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

report = f"""# Zippto Night Owl — Are late-night orders making or losing money?

**Decision: keep night delivery only where it can pay. End blanket free delivery,
charge a night fee and/or minimum basket, and shrink Hyderabad & Gurugram night
stores first. Bengaluru is near break-even; the current 16-store, free-delivery
model loses {inr(-K['night_margin_per_order'])} on every night order.**

- Dashboard: {DASH}
- Repository: {REPO}
- Period: 3 Aug – 22 Nov 2026 (16 weeks). Night launch 28 Sep 2026; 8 weeks, 56 nights.
- Night = 00:00–04:00 IST. Since launch = on/after 28 Sep 2026 00:00 IST.
- All answers on cleaned delivered orders; SQL in `sql/answers.sql`, Python in `src/build.py`,
  cross-checked equal (see `tests/test_sql.py`).

## 1. Headline numbers

| Metric (since launch) | Night | Day |
|---|---:|---:|
| Orders | {K['night_orders']:,} ({K['night_share_pct']}%) | {K['day_orders']:,} |
| AOV (GMV) | {inr(K['night_aov'])} | {inr(K['day_aov'])} |
| On-time % | {K['night_ontime_pct']}% | {K['day_ontime_pct']}% |
| Refund rate | {K['night_refund_rate_pct']}% | {K['day_refund_rate_pct']}% |
| Contribution / order | **{inr(K['night_margin_per_order'])}** | **{inr(K['day_margin_per_order'])}** |
| Contribution / order (refund-adjusted) | {inr(K['night_margin_refund_adj'])} | {inr(A['q6_margin_per_order']['day']['refund_adjusted'])} |

Night customers are loyal ({K['night_repeat_rate_pct']}% repeat) and service is
better at night (on-time {K['night_ontime_pct']}% vs {K['day_ontime_pct']}%), but the
basket is {inr(K['day_aov']-K['night_aov'])} smaller and fixed night-store cost is spread
over only {B['actual_orders_per_store_night']} orders per store-night.

## 2. Data quality (M1)

Row bridge: {R['bridge']['raw_rows']:,} raw → −{R['bridge']['duplicates_removed']:,} duplicates
→ −{R['bridge']['test_orders_removed']:,} test → −{R['bridge']['cancelled_removed']:,} cancelled
→ −{R['bridge']['refund_rows_separated']:,} refund rows separated
→ **{R['bridge']['clean_delivered']:,} clean delivered orders**.

| Issue | Rows affected | Fix |
|---|---:|---|
{dq_md}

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
{answers_md}

Full SQL: `sql/cleaning.sql` + `sql/answers.sql` (SQLite dialect, ports to DuckDB/Postgres).
Every answer was computed independently in Python and SQL and matched exactly.

## 4. Unit economics (M2)

Net revenue = 22% × (GMV − discount) + delivery fee (cost sheet). Contribution =
net revenue − rider cost by IST hour − ₹7 packaging − night-store allocation.
Night-store cost = 16 stores × 56 nights × ₹2,300 = {inr(B['store_cost_total'],0)},
spread over {K['night_orders']:,} night orders = {inr(B['alloc_per_night_order'])}/order,
including any zero-order store-nights (in this data every enabled store-night had
at least one order, but the cost base is all 896 store-nights regardless).

Night waterfall per order: GMV {inr(K['night_aov'])} → net revenue
{inr(R['margin_waterfall']['night'][2]['value'])} → rider {inr(R['margin_waterfall']['night'][3]['value'])}
→ packaging −₹7.00 → night store {inr(R['margin_waterfall']['night'][5]['value'])}
→ **contribution {inr(K['night_margin_per_order'])}**.
Variable contribution before fixed store cost is +{inr(B['variable_contribution_per_night_order'])}/order:
night orders cover their own rider and packaging, but not the cost of keeping
16 stores open all night at {B['actual_orders_per_store_night']} orders/store-night.

| City | Night orders | Net GMV (since launch) | Night AOV | Night margin/order | Day margin/order | Orders/store-night |
|---|---:|---:|---:|---:|---:|---:|
{city_md}

Break-even: **{B['breakeven_orders_per_store_night']} orders/store-night** needed vs
{B['actual_orders_per_store_night']} actual; or +{inr(B['fee_needed_per_night_order'])} fee per night
order; or night AOV of {inr(B['aov_needed'])} (vs {inr(K['night_aov'])} today).
Bengaluru ({inr(A['q7_worst_city']['all_cities']['Bengaluru'])}/order, 44.96 orders/store-night)
is one small fee away from profit. Hyderabad ({inr(A['q7_worst_city']['all_cities']['Hyderabad'])})
and Gurugram ({inr(A['q7_worst_city']['all_cities']['Gurugram'])}) need structural change:
fewer night stores, fewer nights, or exit.

Refund treatment: the headline margin follows the brief/cost-sheet formula.
Refund-adjusting net revenue (22% of retained GMV) makes night
{inr(K['night_margin_refund_adj'])}/order — the conclusion does not change.

## 5. Experiment readout (M4)

Intention-to-treat: all {sum(g['assigned_users'] for g in E['groups']):,} assigned users,
including zero-order users. {E['fee_compliance']}

| Group | Assigned | Conversion | Night orders/user | Orders/converter | AOV | Margin/order | Margin/user |
|---|---:|---:|---:|---:|---:|---:|---:|
{exp_md}

- Lift: **+{E['lift_pct']}%** night orders per assigned user
  (95% CI +{E['lift_ci_low_pct']}% to +{E['lift_ci_high_pct']}%, bootstrap;
  Welch p = {E['p_value']:.2g}). The effect on orders is real.
- But it is bought, not earned: conversion barely moves
  ({E['groups'][0]['conversion_pct']}% vs {E['groups'][1]['conversion_pct']}%);
  existing night users order more often, AOV is flat, and margin per assigned user
  is worse under free delivery ({inr(E['groups'][0]['margin_per_user'])} vs
  {inr(E['groups'][1]['margin_per_user'])} fully loaded;
  {inr(E['groups'][0]['variable_margin_per_user'])} vs {inr(E['groups'][1]['variable_margin_per_user'])}
  before fixed store cost).
- Novelty decay: weekly lift {weekly_exp}. By week 8 the lift is ~0 —
  the early spike was novelty, not a durable habit at zero fee.
- Randomisation balance: pre-launch orders/user, pre-launch GMV/user and tenure
  standardised differences are all < 0.03; city mix is balanced. No contamination
  in fees (perfect compliance above).
- Could it be wrong? The order lift CI excludes zero by a wide margin; the margin
  conclusion would need the ₹25 control fee to be worthless, which it is not.
  Main caveat: 8 weeks cannot measure long-run retention value of night users.

Effect sizes (free − control, Welch 95% CIs): conversion
{E['effects']['conversion_pp']['diff']:+.2f} pp (CI {E['effects']['conversion_pp']['ci_low']:+.2f} to
{E['effects']['conversion_pp']['ci_high']:+.2f}, p = {E['effects']['conversion_pp']['p_value']:.3f} — no proven
conversion gain); AOV {inr(E['effects']['aov_per_order']['diff'])} (CI
{inr(E['effects']['aov_per_order']['ci_low'])} to {inr(E['effects']['aov_per_order']['ci_high'])},
p = {E['effects']['aov_per_order']['p_value']:.3f} — flat); margin/assigned user
{inr(E['effects']['margin_per_user']['diff'])} (CI {inr(E['effects']['margin_per_user']['ci_low'])} to
{inr(E['effects']['margin_per_user']['ci_high'])}); variable margin/assigned user
{inr(E['effects']['variable_margin_per_user']['diff'])} (CI
{inr(E['effects']['variable_margin_per_user']['ci_low'])} to
{inr(E['effects']['variable_margin_per_user']['ci_high'])}). Orders/converter
({E['groups'][0]['orders_per_converter']} vs {E['groups'][1]['orders_per_converter']}) is descriptive
only, because it conditions on buying.

Ambiguity audit (what could an answer key define differently?):
- On-time uses delivered ≤ promised; the promise is 15 min at night vs 10 min in
  the day. Strict < would give night {R['sensitivity']['ontime_strict_less_than_pct']['night']}% /
  day {R['sensitivity']['ontime_strict_less_than_pct']['day']}%.
- AOV is gross GMV/order as asked; net of refunds it is night
  {inr(R['sensitivity']['aov_net_of_refunds']['night'])} / day
  {inr(R['sensitivity']['aov_net_of_refunds']['day'])}.
- {R['sensitivity']['q2_note']}
- {R['sensitivity']['q7_note']}
- Headline margin follows the brief formula; refund-adjusted margin is shown
  alongside everywhere it matters. Store-night cost base is all 896 enabled
  store-nights; {R['sensitivity']['store_nights_with_zero_orders']} of them had zero orders
  (minimum 10 orders), so including zero-order nights changes nothing here —
  but the formula is ready if it had.

## 6. Dashboard (M5)

Live at {DASH} — filters for city, hour band, week and experiment group;
KPIs, city/hour economics, experiment, data quality, the 12 answers, a CFO
simulator and bonus views. All numbers are generated from the same pipeline
output as this report (`docs/data.json` ← `src/build.py`).

## 7. Bonus

- **Daytime halo:** free-delivery users placed {R['halo']['rows'][2]['diff']:+.4f} more
  day orders/user than control in difference-in-differences (95% CI
  {R['halo']['rows'][2]['ci_low']} to {R['halo']['rows'][2]['ci_high']},
  p = {R['halo']['rows'][2]['p_value']:.3f}) — directionally positive, not significant.
  No proven halo to subsidise night losses.
- **4-week night forecast:** {', '.join(str(f['forecast']) for f in R['forecast']['series'][-4:])}
  orders/week (80% intervals in dashboard). Model chosen by backtest:
  {R['forecast']['backtest']['chosen_model']} (MAPE
  {R['forecast']['backtest']['candidates_mape_pct'][R['forecast']['backtest']['chosen_model']]}%
  vs {R['forecast']['backtest']['candidates_mape_pct']['naive_last_week']}% naive).
  Underlying trend is {R['forecast']['trend_pct_per_week']}%/week — demand is gently falling.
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
"""
(REP / 'report.md').write_text(report)

memo = f"""# CFO memo — Zippto Night Owl (1 page)

**Decision requested:** Stop blanket free night delivery now. Keep night delivery
in Bengaluru/Mumbai with a night fee (≥{inr(B['fee_needed_per_night_order'],0)}) and/or minimum
basket; cut night stores/nights in Hyderabad & Gurugram first. Review in 4 weeks
against break-even of {B['breakeven_orders_per_store_night']} orders/store-night.

**Evidence**
1. **Night loses money per order.** Contribution {inr(K['night_margin_per_order'])}/night order
   vs +{inr(K['day_margin_per_order'])}/day order since launch. Variable contribution is
   +{inr(B['variable_contribution_per_night_order'])}, but 16 stores × 56 nights × ₹2,300 spread over
   {B['actual_orders_per_store_night']} orders/store-night ({inr(B['alloc_per_night_order'])}/order) sinks it.
   Bengaluru is near break-even ({inr(A['q7_worst_city']['all_cities']['Bengaluru'])}); Hyderabad
   ({inr(A['q7_worst_city']['all_cities']['Hyderabad'])}) and Gurugram ({inr(A['q7_worst_city']['all_cities']['Gurugram'])}) are not close.
2. **Free delivery buys orders, not profit.** +{E['lift_pct']}% night orders/assigned user
   (95% CI +{E['lift_ci_low_pct']} to +{E['lift_ci_high_pct']}%), but margin/assigned user is
   {inr(E['groups'][0]['margin_per_user'])} vs {inr(E['groups'][1]['margin_per_user'])} control, conversion is flat,
   and weekly lift decays {E['weekly'][0]['lift_pct']}% → {E['weekly'][-1]['lift_pct']}% by week 8.
3. **No proven halo, demand gently falling.** Daytime DiD halo
   {R['halo']['rows'][2]['diff']:+.3f} orders/user (p = {R['halo']['rows'][2]['p_value']:.2f}, not significant);
   night demand trend {R['forecast']['trend_pct_per_week']}%/week. Loyalty is real
   ({K['night_repeat_rate_pct']}% repeat, on-time {K['night_ontime_pct']}%) — worth keeping where density pays.

**Risks:** fee may cut frequency further (test fee levels by city); cutting stores
may hurt the 10-minute promise; 8 weeks cannot prove long-run retention value.

**Next action:** Growth + Finance to implement fee/min-basket and Hyderabad/
Gurugram store cuts within 1 week; success = night contribution ≥ ₹0/order and
≥{B['breakeven_orders_per_store_night']} orders/store-night in kept cities within 4 weeks.

Dashboard: {DASH} · Repo: {REPO}
"""
(REP / 'cfo-memo.md').write_text(memo)

ai = f"""# AI judgment — where AI helped, how it was checked, where it was wrong

## Where AI helped
- Drafting the cleaning/analysis pipeline, SQL for the 12 questions, experiment
  statistics (bootstrap/Welch/DiD), dashboard HTML/CSS/JS, and report structure.
- Auditing the raw data systematically (status/source/city/test/duplicate/refund/
  timestamp profiling) before any modelling.

## How every number was checked
- **SQL vs Python:** all 12 answers computed independently in Python (`src/build.py`)
  and in SQL from raw CSVs (`sql/cleaning.sql`, `sql/answers.sql`);
  `tests/test_sql.py` asserts they match. They do.
- **Row bridge:** {R['bridge']['raw_rows']:,} raw = {R['bridge']['clean_delivered']:,} clean delivered
  + {R['bridge']['duplicates_removed']:,} duplicates + {R['bridge']['test_orders_removed']:,} test
  + {R['bridge']['cancelled_removed']:,} cancelled + {R['bridge']['refund_rows_separated']:,} refunds.
- **Denominators:** experiment uses all assigned users incl. zero orders;
  repeat rate uses night customers; refund rate uses GMV of the original band.
- **Timezone spot-check:** duplicate pairs show the same instant in UTC and IST,
  confirming legacy_pos = UTC, app = IST.
- **Balance checks** before trusting the experiment; fee-compliance check
  (free group ₹0, control ₹25 at night) before interpreting lift.

## One place AI was wrong (real, caught in this project)
The first audit joined refunds to delivered orders on `order_id` directly and found
**zero** matching refunds — which would have understated refunds to nil in net GMV.
Inspection showed refund IDs carry a `-R` suffix (`O0306630-R`) and are timestamped
exactly 6 hours after the original order. Fix: strip `-R`, link to the base order,
attribute city/night band/launch window from the original. A second near-miss:
exact-row dedupe finds only 1,133 duplicates; the correct order_id dedupe removes
{A['q10_duplicates_removed']:,}, because cross-system copies differ in city spelling and
timestamp representation. Both errors were caught by profiling, not by trusting
the first query. A later independent QA pass also caught three presentation
errors — an exact-duplicate subset count computed after numeric conversion
(2,155 instead of the raw-string 1,133), city-variant rows undercounted by
case-insensitive comparison (77,694 instead of 102,359), and the HTML report
showing raw Markdown — all fixed and re-tested before submission.

## Decisions not delegated to AI
Duplicate definition, refund attribution, margin formula (brief vs refund-adjusted
sensitivity), experiment estimand (ITT), and the keep/shrink recommendation were
decided from the brief, cost sheet and evidence — AI implemented and checked them.
"""
(REP / 'ai-judgment.md').write_text(ai)

walk = f"""# Walkthrough notes (easy English)

## 3-line summary
Zippto night delivery loses {inr(-K['night_margin_per_order'])} per order because small baskets
({inr(K['night_aov'])} AOV) cannot cover rider + keeping 16 stores open all night.
Free delivery lifted night orders +{E['lift_pct']}%, but margin per user got worse and the
lift decayed to ~0 by week 8. Keep night only where density pays (Bengaluru first),
charge a night fee/minimum basket, and shrink Hyderabad & Gurugram night stores.

## Likely questions
**How did you clean duplicates?** Same order_id appears twice — once from app, once
from legacy POS. Business fields are identical; only city spelling and timestamp
format differ (UTC vs IST of the same instant). I kept one per order_id: removed
{A['q10_duplicates_removed']:,}. Exact-match dedupe would miss most of them.

**Timezone?** legacy_pos rows end with Z = UTC, {A['q11_utc_rows']:,} rows. I converted
+5:30 to IST before applying the 00:00–04:00 night rule. Example: 20:30 UTC = 02:00 IST = night.

**Refunds?** Separate negative rows with `-R` in the ID, 6 hours after the order.
I linked them back to the original order, so a 1 AM order refunded at 7 AM still
counts as a night refund. Night refund rate {K['night_refund_rate_pct']}%, day {K['day_refund_rate_pct']}%.

**Margin formula?** Net revenue = 22% × (GMV − discount) + delivery fee. Minus rider
(₹58 at night), packaging ₹7, and night-store cost: 16 stores × 56 nights × ₹2,300
÷ {K['night_orders']:,} night orders = {inr(B['alloc_per_night_order'])}/order. Result: night
{inr(K['night_margin_per_order'])}, day +{inr(K['day_margin_per_order'])}. Break-even is
{B['breakeven_orders_per_store_night']} orders/store-night; actual is {B['actual_orders_per_store_night']}.

**Could the experiment be wrong?** Randomisation is balanced (pre-launch behaviour
almost identical), fees complied perfectly, lift CI is +{E['lift_ci_low_pct']}% to
+{E['lift_ci_high_pct']}% so orders really rose. But margin/user fell and lift decayed
weekly {weekly_exp} — so free delivery is not profitable or durable. Caveat: 8 weeks
cannot measure long-term retention.

**Forecast?** Backtested on the last 2 weeks; chosen model MAPE
{R['forecast']['backtest']['candidates_mape_pct'][R['forecast']['backtest']['chosen_model']]}%.
Trend is {R['forecast']['trend_pct_per_week']}%/week. Intervals are shown; it assumes no price changes.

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
"""
(REP / 'walkthrough.md').write_text(walk)

submission = f"""# Submission

- Repository (public): {REPO}
- Live dashboard: {DASH}
- Report (HTML): {DASH}report.html
- Report (PDF): {DASH}report.pdf
- CFO memo: {REPO}/blob/main/report/cfo-memo.md
- AI judgment: {REPO}/blob/main/report/ai-judgment.md
- SQL: {REPO}/blob/main/sql/answers.sql · Notebook: {REPO}/blob/main/notebook/analysis.ipynb

## What I built (3 lines)
A reproducible cleaning + unit-economics + experiment pipeline (Python and SQL,
cross-checked) answering all 12 questions on 316,981 clean delivered orders.
A live dashboard with city/hour/week/group filters, CFO simulator, forecast,
halo analysis and ask-the-data. Finding: night loses {inr(-K['night_margin_per_order'])}/order and
free delivery buys decaying orders at worse margin — keep night only where
density pays, charge a fee/minimum basket, shrink Hyderabad & Gurugram first.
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
# Markdown syntax is stripped; tables are set in a small mono font.
try:
    import sys
    sys.path.insert(0, '/tmp/pylibs')
    from fpdf import FPDF
    pdf = FPDF(); pdf.set_auto_page_break(True, 15); pdf.add_page()
    pdf.set_font('helvetica', 'B', 16)
    pdf.multi_cell(0, 8, 'Zippto Night Owl - Report')
    text = report.replace('₹', 'Rs ').replace('—', '-').replace('–', '-').replace('×', 'x').replace('÷', '/')
    text = text.replace('**', '').replace('`', '')
    text = text.encode('latin-1', 'replace').decode('latin-1')
    import textwrap
    for line in text.splitlines():
        if re.match(r'^\|[\s:|-]+\|$', line):
            continue
        pdf.set_x(10)
        if line.startswith('#'):
            pdf.set_font('helvetica', 'B', 12)
            for w in textwrap.wrap(line.lstrip('# '), 95) or ['']:
                pdf.set_x(10); pdf.multi_cell(190, 7, w)
            pdf.set_font('helvetica', '', 10)
        elif line.startswith('|'):
            pdf.set_font('courier', '', 6.5)
            cells = [c.strip() for c in line.strip('|').split('|')]
            for w in textwrap.wrap('  |  '.join(cells), 150) or ['']:
                pdf.set_x(10); pdf.multi_cell(190, 4.5, w)
            pdf.set_font('helvetica', '', 10)
        elif line.strip():
            for w in textwrap.wrap(line, 112) or ['']:
                pdf.set_x(10); pdf.multi_cell(190, 5.5, w)
        else:
            pdf.ln(3)
    pdf.output(str(ROOT / 'report' / 'report.pdf'))
    print('PDF written')
except Exception as e:
    print('PDF skipped:', e)
print('report files written')
