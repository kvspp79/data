# My walkthrough notes (easy English)

## My 3-line summary

Zippto night delivery loses ₹21.52 per order
because night baskets are small (₹475.08 AOV) and cannot cover
the rider cost plus keeping 16 stores open all night. Free delivery increased
night orders by +14.85%, but margin per user became worse and the
effect became almost zero by week 8. So I suggest keeping night delivery only
where enough orders come in (Bengaluru first), charging a night fee or minimum
basket, and reducing night stores in Hyderabad and Gurugram.

## Questions I may get, and my answers

**How did you clean duplicates?** The same order_id comes twice — once from
the app and once from the old POS system. Order details are the same; only
city spelling and time format differ (UTC vs IST for the same time). I kept
one row per order_id and removed 3,702. Removing
only exact matching rows would miss most duplicates.

**What did you do about time zones?** Legacy POS rows end with Z, which means
UTC. There were 102,224 such rows. I converted them to IST by
adding 5 hours 30 minutes before applying the 00:00–04:00 night rule.
Example: 20:30 UTC = 02:00 IST, so it is a night order.

**What did you do about refunds?** Refunds are separate negative rows with
`-R` in the ID, coming 6 hours after the order. I linked them back to the
original order, so a 1 AM order refunded at 7 AM still counts as a night
refund. Night refund rate is 2.72% and day is
1.81%.

**What is your margin formula?** Net revenue = 22% × (GMV − discount) +
delivery fee. From that I subtract rider cost (₹58 at night), packaging ₹7,
and night store cost: 16 stores × 56 nights × ₹2,300 ÷
29,343 night orders = ₹70.23 per
order. Final result: night -₹21.52, day
+₹97.17. Break-even is
47.22 orders per store per night; actual is
32.75.

**Could the experiment result be wrong?** Both groups were similar before
launch and fees were charged correctly, and the lift confidence interval
(+10.29% to +19.9%) shows orders really
increased. But margin per user became worse and weekly lift fell
(36.57% → 27.19% → 12.05% → 14.42% → 10.19% → 12.51% → 7.47% → -0.03%), so free delivery is not profitable and the effect did not
last. One limitation: 8 weeks cannot show long-term customer retention.

**How did you forecast?** I tested my methods on past weeks first. The method
I picked had MAPE
2.57%.
Demand trend is -1.37% per week. I also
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
