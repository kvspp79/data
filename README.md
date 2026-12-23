# Zippto Night Owl — are late-night orders making or losing money?

Hi, I am Praneeth. This is my project on Zippto's night delivery (12 AM to 4 AM).
My question was simple: is Zippto making money on these night orders, or losing
money? I cleaned the data, answered the 12 questions from the brief, checked the
free-delivery experiment, and made a dashboard to show everything.

**Short answer: night orders lose money.** Since the night launch on 28 Sep 2026,
one night order loses **₹21.52** on average, while one day order makes
**+₹97.17**. My suggestion is to stop free delivery for everyone, keep night
delivery only in Bengaluru and Mumbai with a small night fee (at least ₹22)
and/or a minimum basket value, and reduce night stores in Hyderabad and
Gurugram first.

## Start here (30 seconds)

| What | Link |
|---|---|
| **Dashboard (live website)** | https://kvspp79.github.io/data/ |
| **Report** | https://kvspp79.github.io/data/report.html |
| **Report PDF** | https://kvspp79.github.io/data/report.pdf |
| **Repository (this code)** | https://github.com/kvspp79/data |

No login is needed for any link. If you only open one thing, open the
dashboard and read the top answer, then click the tabs in order.

## Where each rubric item lives

| Rubric | Where to see it |
|---|---|
| M1 Data quality | Dashboard **Data quality** tab · Report §2 · `sql/cleaning.sql` |
| M2 Unit economics | Dashboard **Unit economics** tab · Report §4 |
| M3 12 questions | Dashboard **12 answers** tab · Report §3 · `sql/answers.sql` (Q1–Q12) |
| M4 Experiment | Dashboard **Experiment** tab · Report §5 |
| M5 Dashboard | https://kvspp79.github.io/data/ (filters + 6 tabs) · Report §6 |
| M6 CFO memo (1 page) | Report §11 · standalone [report/cfo-memo.md](report/cfo-memo.md) |
| M7 AI judgment | [report/ai-judgment.md](report/ai-judgment.md) |
| Bonus | Dashboard **Bonus** tab (halo, forecast, city prediction + decision scenarios, ask-the-data) and **Unit economics** tab (simulator, sensitivity, store ranking, 30–60–90 plan) · Report §7–§8 |

## How to use the website

1. Open https://kvspp79.github.io/data/ in any browser. No login is needed.
2. At the top you will see the main question and my answer, and below that the
   main numbers (night orders, night AOV, night margin per order, on-time %,
   refund rate, repeat rate, net GMV).
3. Use the **filters** to see a smaller part of the data:
   - **City** — All cities, Bengaluru, Mumbai, Gurugram or Hyderabad.
   - **Hour band** — all hours, night (00:00–04:00), or a day band.
   - **Week starting** — pick one week, or keep all weeks.
   - **Experiment group** — all users, free delivery, or control.
   After you change a filter, the numbers and charts update for that selection.
   Press **Reset** to go back to the full numbers.
4. Click the **tabs** to see each part of my work:
   - **Overview** — orders and margin by city and by hour band. You can click a
     city row in the table to filter the page to that city.
   - **Unit economics** — how much money one order makes or loses, city by city
     and hour by hour, plus the break-even numbers, a sensitivity chart (which
     lever moves night margin most), my keep/watch/shrink ranking of all 16
     night stores, and my 30–60–90 day plan.
   - **Experiment** — free delivery vs control: orders per user, margin per
     user, and how the effect changed week by week.
   - **Data quality** — every problem I found in the raw data, how many rows it
     affected, and what I did about it.
   - **12 answers** — my answer to each of the 12 questions.
   - **Bonus** — daytime halo check, 4-week night demand forecast, my
     city-by-city prediction for the next 4 weeks with predicted margin under
     four decisions (do nothing / ₹25 fee / shrink Hyderabad+Gurugram / both),
     and the ask-the-data box.
5. Try the **CFO simulator** in the Unit economics tab. Move the sliders for
   delivery fee, basket size, rider cost and number of night stores, and see
   how the margin per order changes. For example, add about ₹22 fee and the
   night margin comes close to zero. When you reduce stores, I kept total
   demand the same, so the same orders are shared by fewer stores.
6. Try **Ask the data** in the Bonus tab. Type a simple question like
   "night margin Hyderabad" or "what happens if we charge a 25 fee", or click
   one of the example questions. It only
   answers from the numbers I calculated, so it will say it does not know
   instead of guessing.

## What I did, step by step

1. **I checked the raw data first.** The orders file had 340,249 rows. I found
   duplicate orders, timestamps in two time zones, city names written in many
   ways, test orders, cancelled orders and refund rows mixed with normal orders.
2. **I cleaned the data.** I kept one row per order, converted all timestamps to
   IST, took the correct city from the store list, removed test and cancelled
   orders, and linked refund rows back to the original order. After cleaning I
   had **316,981 delivered orders**. The full list of problems and fixes is in
   the Data quality tab and in my report.
3. **I answered the 12 questions** in Python, and then I wrote the same answers
   again in SQL from the raw files. Both gave the same answers, which is how I
   checked my work. The SQL is in [sql/answers.sql](sql/answers.sql) and
   [sql/cleaning.sql](sql/cleaning.sql).
4. **I calculated margin per order** using the cost sheet: 22% of
   (GMV − discount) + delivery fee, minus rider cost, minus ₹7 packaging, minus
   the cost of keeping night stores open. Night orders lose ₹21.52 each,
   mainly because 16 stores stay open all night for only about 32.75 orders
   per store per night. Break-even needs 47.22 orders per store per night.
5. **I checked the free-delivery experiment.** Free delivery gave +14.85% more
   night orders per assigned user, but margin per user became worse and the
   effect became almost zero by week 8. So it looks like people tried it
   because it was new and free, not because it became a habit.
6. **I did the bonus work:** daytime halo check (no clear proof), national
   and city-level 4-week forecasts chosen by backtest, a prediction of margin
   under four decisions (only ₹25 fee + shrinking Hyderabad/Gurugram together
   is predicted to cross zero), the simulator and ask-the-data box, plus
   robustness checks — sensitivity chart, margin confidence interval fully
   below zero, keep/watch/shrink ranking of all 16 night stores, and a
   30–60–90 day plan with guardrails and stop rules.
7. **I made the dashboard and report** from the same calculated numbers, so the
   website, report and memo all show the same values.

## My 12 answers

| # | Question | My answer |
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

## How to run my code

You need Python 3. Then:

1. Unzip the dataset given in the brief into `data/raw/`, so you have files like
   `data/raw/orders.csv`, `customers.csv`, `experiment_assignment.csv`,
   `stores.csv`, `riders.csv`, `cost_sheet.json` and `cost_rider_by_hour.csv`.
   I did not upload the raw data to this public repo because it has customer
   level details.
2. Install the packages: `pip install -r requirements.txt`
3. Run my main pipeline: `python3 src/build.py`
   This cleans the data and writes my results to `outputs/` and the dashboard
   data to `docs/data.json`.
4. Make the report files: `python3 src/make_report.py`
   This writes the report, CFO memo and other notes in `report/`, plus
   `docs/report.html` and `report/report.pdf`.
5. Check my answers: `python3 tests/test_sql.py && python3 tests/test_results.py`
   The first test runs my SQL from the raw files and checks all 12 answers match
   my Python answers. The second test checks the main numbers and dashboard
   filter values.
6. To see the website on your own computer:
   `python3 -m http.server -d docs 8000` and open http://localhost:8000
7. The live website is the `docs/` folder published with GitHub Pages from the
   `main` branch.

## Files in this repo

| Path | What is inside |
|---|---|
| `docs/` | My dashboard website (HTML, CSS, JavaScript) and its data file |
| `src/build.py` | My main code: cleaning, 12 answers, margin, experiment, forecast, prediction |
| `src/make_report.py` | Code that writes my report, memo and notes from the results |
| `sql/cleaning.sql` | My SQL cleaning steps |
| `sql/answers.sql` | My SQL queries for the 12 questions |
| `notebook/analysis.ipynb` | A notebook where I show the main results step by step |
| `outputs/` | My result files (JSON and CSV, incl. `city_forecast.csv` and `scenario_prediction.csv`) |
| `report/` | My full report, CFO memo, AI judgment note, walkthrough notes |
| `tests/` | Tests I used to check SQL vs Python and the main numbers |

## Definitions I used

- Night means orders placed from 00:00 to 04:00 IST. "Since launch" means on or
  after 28 Sep 2026, 00:00 IST.
- I answered the questions using cleaned, delivered orders only.
- Refund rows are linked to the original order, so a night order refunded in
  the morning still counts as a night refund.
- Margin per order = 22% × (GMV − discount) + delivery fee − rider cost
  − ₹7 packaging − night store cost per order. Night store cost is
  16 stores × 56 nights × ₹2,300, shared over all night orders.
- For the experiment I counted all assigned users, including users who never
  ordered. Counting only buyers would give a wrong answer.
- One thing to note: on-time promise is 15 minutes at night and 10 minutes in
  the day, so night on-time % looks better partly because the promise is
  easier. I have mentioned this wherever I compare on-time %.

## How I checked my work

- I calculated all 12 answers in Python and again in SQL. They matched.
- Row count check: 340,249 raw rows = 316,981 clean delivered + 3,702
  duplicates + 900 test + 8,661 cancelled + 10,005 refund rows.
- I checked the dashboard filters for all 945 filter combinations, so the
  numbers on the website are correct for every selection.
- For the forecast, I tested 4 simple methods on past weeks (rolling-origin
  backtest) and picked the lowest-error method for the country and for each
  city. City forecasts add up exactly to the national forecast, and my
  scenario prediction shows ranges and assumptions instead of one fake-exact
  number.

## Limitations

- I used the costs given in the cost sheet. Real rider and store costs may
  change with distance, time and city.
- I have only 8 weeks after launch, so I cannot fully separate the "new thing"
  effect from season effects.
- My forecast assumes prices and stores stay the same. In the scenario
  prediction I estimated the fee demand fall from my own experiment and
  assumed 85% of shrunk-city demand is retained; both are stated with ranges,
  and the combined scenario range still includes negative margin.
