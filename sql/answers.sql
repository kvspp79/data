-- The 12 business questions. Run sql/cleaning.sql first.
-- Night = 00:00-04:00 IST. Since launch = ist >= 2026-09-28. Delivered, cleaned only.

-- Q1: delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS q1_delivered_orders FROM delivered;

-- Q2: net GMV (GMV - refunds attributed to original order) by city since launch, ranked
SELECT city, ROUND(SUM(gmv - refund_abs), 2) AS net_gmv
FROM delivered WHERE since_launch = 1 GROUP BY city ORDER BY net_gmv DESC;

-- Q3: share of orders since launch that are night orders (%)
SELECT ROUND(100.0 * SUM(night) / COUNT(*), 2) AS q3_night_share_pct
FROM delivered WHERE since_launch = 1;

-- Q4: AOV (GMV), night vs day, since launch
SELECT night, ROUND(AVG(gmv), 2) AS aov FROM delivered
WHERE since_launch = 1 GROUP BY night ORDER BY night;

-- Q5: on-time % (delivered within promised minutes), night vs day, since launch
SELECT night, ROUND(100.0 * AVG(on_time), 2) AS ontime_pct FROM delivered
WHERE since_launch = 1 GROUP BY night ORDER BY night;

-- Q6: contribution margin per order, night vs day, since launch.
-- Net revenue = 22%*(GMV-discount)+delivery fee, minus rider (by IST hour),
-- packaging Rs 7, and night-store cost spread over night orders
-- (16 stores x 56 nights x Rs 2,300, including zero-order store-nights).
SELECT night,
       ROUND(AVG(0.22 * (gmv - discount) + delivery_fee - rider_cost - 7.0)
             - CASE WHEN night = 1
                    THEN (SELECT store_night_total FROM costs) / SUM(night) ELSE 0 END, 2)
       AS margin_per_order
FROM delivered WHERE since_launch = 1 GROUP BY night ORDER BY night;

-- Q7: city with most negative contribution margin per night order
-- (store cost allocated within city: 4 night stores/city x 56 nights x Rs 2,300)
SELECT city,
       ROUND(AVG(0.22 * (gmv - discount) + delivery_fee - rider_cost - 7.0)
             - (4 * 56 * 2300.0) / COUNT(*), 2) AS margin_per_night_order
FROM delivered WHERE since_launch = 1 AND night = 1
GROUP BY city ORDER BY margin_per_night_order ASC;

-- Q8: night repeat rate (customers with 2+ night orders / customers with 1+), since launch
SELECT COUNT(*) AS night_customers, SUM(c >= 2) AS repeat_customers,
       ROUND(100.0 * AVG(c >= 2), 2) AS repeat_rate_pct
FROM (SELECT customer_id, COUNT(*) AS c FROM delivered
      WHERE since_launch = 1 AND night = 1 GROUP BY customer_id);

-- Q9: refund rate (refunded GMV as % of GMV), night vs day, since launch
-- (refunds attributed to the original order's night/day band)
SELECT night, ROUND(100.0 * SUM(refund_abs) / SUM(gmv), 2) AS refund_rate_pct
FROM delivered WHERE since_launch = 1 GROUP BY night ORDER BY night;

-- Q10: duplicate order rows removed
SELECT duplicates_removed AS q10_duplicates_removed FROM raw_stats;

-- Q11: raw rows with UTC timestamps
SELECT utc_rows AS q11_utc_rows FROM raw_stats;

-- Q12: experiment — night orders per assigned user (ITT: all assigned users,
-- including zero-order users) and % lift
WITH per_group AS (
  SELECT a.experiment_group,
         1.0 * COUNT(d.order_id) / COUNT(DISTINCT a.customer_id) AS night_orders_per_user
  FROM experiment_assignment a
  LEFT JOIN delivered d ON d.customer_id = a.customer_id AND d.since_launch = 1 AND d.night = 1
  GROUP BY a.experiment_group
)
SELECT experiment_group,
       ROUND(night_orders_per_user, 4) AS night_orders_per_user,
       ROUND(100.0 * (night_orders_per_user
             / (SELECT night_orders_per_user FROM per_group WHERE experiment_group = 'control') - 1), 2)
         AS lift_vs_control_pct
FROM per_group;
