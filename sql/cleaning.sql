-- Zippto Night Owl cleaning (SQLite dialect; logic ports directly to DuckDB/Postgres).
-- Assumes raw CSVs imported as text tables: raw_orders, stores, experiment_assignment.
-- Rules: legacy_pos timestamps are UTC -> IST (+5:30); app timestamps are IST.
-- Dedupe by order_id (duplicate pairs are identical on business fields; only city
-- spelling and/or timestamp representation differ). Canonical city from stores.
-- Test orders excluded. Refunds ('-R' suffix) attributed to the base order.

DROP TABLE IF EXISTS deduped;
CREATE TABLE deduped AS
SELECT * FROM (
  SELECT o.*,
         CASE WHEN o.source_system = 'legacy_pos'
              THEN datetime(o.created_at, '+5 hours', '+30 minutes')
              ELSE o.created_at END AS ist,
         s.city AS city_canonical,
         ROW_NUMBER() OVER (PARTITION BY o.order_id
                            ORDER BY CASE WHEN o.source_system = 'app' THEN 0 ELSE 1 END) AS rn
  FROM raw_orders o JOIN stores s ON s.store_id = o.store_id
) WHERE rn = 1;

DROP TABLE IF EXISTS refunds;
CREATE TABLE refunds AS
SELECT REPLACE(order_id, '-R', '') AS base_order_id, -CAST(gmv AS REAL) AS refund_abs
FROM deduped WHERE status = 'REFUNDED' AND is_test = 'False';

DROP TABLE IF EXISTS delivered;
CREATE TABLE delivered AS
SELECT d.order_id, d.customer_id, d.store_id, d.city_canonical AS city, d.ist,
       CAST(strftime('%H', d.ist) AS INTEGER) AS hour,
       CASE WHEN CAST(strftime('%H', d.ist) AS INTEGER) < 4 THEN 1 ELSE 0 END AS night,
       CASE WHEN d.ist >= '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS since_launch,
       CAST(d.gmv AS REAL) AS gmv, CAST(d.discount AS REAL) AS discount,
       CAST(d.delivery_fee AS REAL) AS delivery_fee,
       COALESCE(r.refund_abs, 0) AS refund_abs,
       CASE CAST(strftime('%H', d.ist) AS INTEGER)
         WHEN 0 THEN 58 WHEN 1 THEN 58 WHEN 2 THEN 58 WHEN 3 THEN 58
         WHEN 4 THEN 42 WHEN 5 THEN 42 WHEN 22 THEN 42 WHEN 23 THEN 42 ELSE 34 END AS rider_cost,
       CASE WHEN CAST(d.delivered_minutes AS REAL) <= CAST(d.promised_minutes AS REAL)
            THEN 1 ELSE 0 END AS on_time,
       e.experiment_group
FROM deduped d
LEFT JOIN refunds r ON r.base_order_id = d.order_id
LEFT JOIN experiment_assignment e ON e.customer_id = d.customer_id
WHERE d.status = 'DELIVERED' AND d.is_test = 'False';

DROP TABLE IF EXISTS raw_stats;
CREATE TABLE raw_stats AS
SELECT (SELECT COUNT(*) FROM raw_orders) AS raw_rows,
       (SELECT COUNT(*) FROM raw_orders WHERE created_at LIKE '%Z') AS utc_rows,
       (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM deduped) AS duplicates_removed;

-- Night store cost: 16 night-enabled stores x 56 nights x Rs 2,300 (incl. zero-order nights)
DROP TABLE IF EXISTS costs;
CREATE TABLE costs AS SELECT 16 * 56 * 2300.0 AS store_night_total;
