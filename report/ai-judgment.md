# AI judgment — where I used AI, how I checked it, and where it was wrong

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
- **Row count check:** 340,249 raw rows =
  316,981 clean delivered +
  3,702 duplicates +
  900 test +
  8,661 cancelled +
  10,005 refund rows.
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
but the correct number is 3,702, because the app copy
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
