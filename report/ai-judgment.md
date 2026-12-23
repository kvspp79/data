# AI judgment — where AI helped, how it was checked, where it was wrong

## Where AI helped
- Drafting the cleaning/analysis pipeline, SQL for the 12 questions, experiment
  statistics (bootstrap/Welch/DiD), dashboard HTML/CSS/JS, and report structure.
- Auditing the raw data systematically (status/source/city/test/duplicate/refund/
  timestamp profiling) before any modelling.

## How every number was checked
- **SQL vs Python:** all 12 answers computed independently in Python (`src/build.py`)
  and in SQL from raw CSVs (`sql/cleaning.sql`, `sql/answers.sql`);
  `tests/test_sql.py` asserts they match. They do.
- **Row bridge:** 340,249 raw = 316,981 clean delivered
  + 3,702 duplicates + 900 test
  + 8,661 cancelled + 10,005 refunds.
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
3,702, because cross-system copies differ in city spelling and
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
