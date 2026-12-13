-- ShopNest (Olist) delivery performance deep dive
-- Engine: PostgreSQL syntax; load step written for DuckDB (run from the data folder).
-- Dates in the files are DD-MM-YYYY HH:MI.

-- LOAD
CREATE OR REPLACE TABLE orders_raw  AS SELECT * FROM read_csv_auto('orders_dataset.csv', all_varchar=true);
CREATE OR REPLACE TABLE items_raw   AS SELECT * FROM read_csv_auto('order_items_dataset.csv', all_varchar=true);
CREATE OR REPLACE TABLE reviews_raw AS SELECT * FROM read_csv_auto('order_reviews_dataset.csv', all_varchar=true, quote='"', escape='"');
CREATE OR REPLACE TABLE customers   AS SELECT * FROM read_csv_auto('customers_dataset.csv', all_varchar=true);
CREATE OR REPLACE TABLE sellers     AS SELECT * FROM read_csv_auto('sellers_dataset.csv', all_varchar=true);
CREATE OR REPLACE TABLE geo_raw     AS SELECT * FROM read_csv_auto('geolocation_dataset.csv', all_varchar=true, quote='"');

CREATE OR REPLACE TABLE orders AS
SELECT order_id, customer_id, order_status,
       TRY_STRPTIME(order_purchase_timestamp, '%d-%m-%Y %H:%M')       AS purchased_at,
       TRY_STRPTIME(order_approved_at, '%d-%m-%Y %H:%M')              AS approved_at,
       TRY_STRPTIME(order_delivered_carrier_date, '%d-%m-%Y %H:%M')   AS handed_to_carrier_at,
       TRY_STRPTIME(order_delivered_customer_date, '%d-%m-%Y %H:%M')  AS delivered_at,
       TRY_STRPTIME(order_estimated_delivery_date, '%d-%m-%Y %H:%M')  AS promised_at
FROM orders_raw;
-- PostgreSQL: TO_TIMESTAMP(col, 'DD-MM-YYYY HH24:MI')

CREATE OR REPLACE TABLE items AS
SELECT order_id, CAST(order_item_id AS INT) AS item_no, product_id, seller_id,
       TRY_STRPTIME(shipping_limit_date, '%d-%m-%Y %H:%M') AS ship_by,
       CAST(price AS DOUBLE) AS price, CAST(freight_value AS DOUBLE) AS freight
FROM items_raw;

-- one review per order (latest), to avoid double counting
CREATE OR REPLACE TABLE reviews AS
SELECT order_id, CAST(review_score AS INT) AS score
FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY review_answer_timestamp DESC) AS rn FROM reviews_raw)
WHERE rn = 1;

-- average coordinates per zip prefix
CREATE OR REPLACE TABLE geo AS
SELECT geolocation_zip_code_prefix AS zip, AVG(CAST(geolocation_lat AS DOUBLE)) AS lat, AVG(CAST(geolocation_lng AS DOUBLE)) AS lng
FROM geo_raw GROUP BY 1;

-- one row per delivered order, with the main seller (first item), route and distance
CREATE OR REPLACE TABLE delivered AS
WITH first_item AS (
  SELECT order_id, seller_id, ship_by FROM items WHERE item_no = 1
),
order_value AS (
  SELECT order_id, SUM(price) AS goods_value, SUM(freight) AS freight_value, COUNT(*) AS n_items
  FROM items GROUP BY order_id
)
SELECT o.*, fi.seller_id, fi.ship_by, ov.goods_value, ov.freight_value, ov.n_items,
       c.customer_state, s.seller_state,
       DATE_DIFF('day', CAST(o.promised_at AS DATE), CAST(o.delivered_at AS DATE)) AS days_vs_promise,
       DATE_DIFF('minute', o.purchased_at, o.delivered_at) / 1440.0 AS total_days,
       DATE_DIFF('minute', o.purchased_at, o.approved_at) / 1440.0 AS approval_days,
       DATE_DIFF('minute', o.approved_at, o.handed_to_carrier_at) / 1440.0 AS seller_days,
       DATE_DIFF('minute', o.handed_to_carrier_at, o.delivered_at) / 1440.0 AS carrier_days,
       DATE_DIFF('minute', o.purchased_at, o.promised_at) / 1440.0 AS promised_days,
       CASE WHEN CAST(o.delivered_at AS DATE) > CAST(o.promised_at AS DATE) THEN 1 ELSE 0 END AS is_late,
       CASE WHEN o.handed_to_carrier_at > fi.ship_by THEN 1 ELSE 0 END AS seller_missed_handover,
       r.score,
       2 * 6371 * ASIN(SQRT(POWER(SIN(RADIANS(gc.lat - gs.lat) / 2), 2)
         + COS(RADIANS(gs.lat)) * COS(RADIANS(gc.lat)) * POWER(SIN(RADIANS(gc.lng - gs.lng) / 2), 2))) AS distance_km
FROM orders o
JOIN first_item fi USING (order_id)
JOIN order_value ov USING (order_id)
JOIN customers c USING (customer_id)
JOIN sellers s ON s.seller_id = fi.seller_id
LEFT JOIN reviews r USING (order_id)
LEFT JOIN geo gc ON gc.zip = c.customer_zip_code_prefix
LEFT JOIN geo gs ON gs.zip = s.seller_zip_code_prefix
WHERE o.order_status = 'delivered' AND o.delivered_at IS NOT NULL AND o.promised_at IS NOT NULL
  AND o.approved_at IS NOT NULL AND o.handed_to_carrier_at IS NOT NULL;

-- Q1. Data audit: order statuses and rows kept
SELECT order_status, COUNT(*) AS orders FROM orders GROUP BY 1 ORDER BY 2 DESC;

-- Q2. Rows used for delivery analysis
SELECT COUNT(*) AS delivered_orders_analysed, ROUND(100.0 * AVG(is_late), 2) AS late_pct,
       ROUND(AVG(total_days), 1) AS avg_days_to_deliver, ROUND(AVG(promised_days), 1) AS avg_days_promised,
       ROUND(MEDIAN(days_vs_promise), 0) AS median_days_vs_promise
FROM delivered;

-- Q3. Late RATE by month (counts hide the rate)
SELECT strftime(purchased_at, '%Y-%m') AS month, COUNT(*) AS orders,
       ROUND(100.0 * AVG(is_late), 1) AS late_pct, ROUND(AVG(promised_days), 1) AS promised_days,
       ROUND(AVG(total_days), 1) AS actual_days
FROM delivered WHERE purchased_at >= '2017-01-01' AND purchased_at < '2018-09-01'
GROUP BY 1 ORDER BY 1;

-- Q4. Where the time goes: stage split, late vs on-time
SELECT CASE WHEN is_late = 1 THEN 'Late' ELSE 'On time' END AS status, COUNT(*) AS orders,
       ROUND(AVG(approval_days), 2) AS approval, ROUND(AVG(seller_days), 2) AS seller_handling,
       ROUND(AVG(carrier_days), 2) AS carrier_transit, ROUND(AVG(total_days), 2) AS total,
       ROUND(100.0 * AVG(seller_missed_handover), 1) AS seller_missed_handover_pct
FROM delivered GROUP BY 1;

-- Q5. Seller handover breach and its effect on lateness
SELECT CASE WHEN seller_missed_handover = 1 THEN 'Seller missed ship-by date' ELSE 'Seller on time' END AS handover,
       COUNT(*) AS orders, ROUND(100.0 * AVG(is_late), 1) AS late_pct
FROM delivered GROUP BY 1;

-- Q6. Same-state vs interstate
SELECT CASE WHEN customer_state = seller_state THEN 'Same state' ELSE 'Interstate' END AS route_type,
       COUNT(*) AS orders, ROUND(100.0 * AVG(is_late), 1) AS late_pct,
       ROUND(AVG(carrier_days), 1) AS carrier_days, ROUND(AVG(distance_km), 0) AS avg_km
FROM delivered GROUP BY 1;

-- Q7. Distance bands
SELECT CASE WHEN distance_km < 100 THEN 'a. <100 km' WHEN distance_km < 500 THEN 'b. 100-500 km'
            WHEN distance_km < 1000 THEN 'c. 500-1,000 km' WHEN distance_km < 2000 THEN 'd. 1,000-2,000 km'
            ELSE 'e. 2,000+ km' END AS distance_band,
       COUNT(*) AS orders, ROUND(100.0 * AVG(is_late), 1) AS late_pct,
       ROUND(AVG(total_days), 1) AS actual_days, ROUND(AVG(promised_days), 1) AS promised_days,
       ROUND(100.0 * SUM(freight_value) / SUM(goods_value), 1) AS freight_pct_of_goods
FROM delivered WHERE distance_km IS NOT NULL GROUP BY 1 ORDER BY 1;

-- Q8. Customer states: late rate (min 500 orders)
SELECT customer_state, COUNT(*) AS orders, ROUND(100.0 * AVG(is_late), 1) AS late_pct,
       ROUND(AVG(total_days), 1) AS actual_days, ROUND(AVG(promised_days), 1) AS promised_days
FROM delivered GROUP BY 1 HAVING COUNT(*) >= 500 ORDER BY late_pct DESC;

-- Q9. Worst routes, seller state to customer state (min 300 orders)
SELECT seller_state || ' -> ' || customer_state AS route, COUNT(*) AS orders,
       ROUND(100.0 * AVG(is_late), 1) AS late_pct, ROUND(AVG(carrier_days), 1) AS carrier_days
FROM delivered GROUP BY 1 HAVING COUNT(*) >= 300 ORDER BY late_pct DESC LIMIT 10;

-- Q10. Promise padding: how many days early do on-time orders arrive?
SELECT CASE WHEN days_vs_promise <= -15 THEN 'a. 15+ days early' WHEN days_vs_promise <= -8 THEN 'b. 8-14 days early'
            WHEN days_vs_promise <= -1 THEN 'c. 1-7 days early' WHEN days_vs_promise = 0 THEN 'd. On promise day'
            WHEN days_vs_promise <= 7 THEN 'e. 1-7 days late' ELSE 'f. 8+ days late' END AS vs_promise,
       COUNT(*) AS orders, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM delivered GROUP BY 1 ORDER BY 1;

-- Q11. Customer impact: review score by lateness
SELECT CASE WHEN days_vs_promise <= 0 THEN 'a. On time' WHEN days_vs_promise <= 3 THEN 'b. 1-3 days late'
            WHEN days_vs_promise <= 7 THEN 'c. 4-7 days late' ELSE 'd. 8+ days late' END AS lateness,
       COUNT(score) AS reviewed_orders, ROUND(AVG(score), 2) AS avg_score,
       ROUND(100.0 * AVG(CASE WHEN score = 1 THEN 1 ELSE 0 END), 1) AS one_star_pct,
       ROUND(100.0 * AVG(CASE WHEN score >= 4 THEN 1 ELSE 0 END), 1) AS four_five_star_pct
FROM delivered WHERE score IS NOT NULL GROUP BY 1 ORDER BY 1;

-- Q12. Seller scorecard (sellers with 100+ delivered orders): worst 10 by late rate
WITH s AS (
  SELECT seller_id, ANY_VALUE(seller_state) AS seller_state, COUNT(*) AS orders,
         AVG(is_late) AS late_rate, AVG(seller_missed_handover) AS handover_miss_rate,
         AVG(seller_days) AS avg_handling_days, AVG(score) AS avg_review
  FROM delivered GROUP BY seller_id HAVING COUNT(*) >= 100
)
SELECT LEFT(seller_id, 8) AS seller, seller_state, orders,
       ROUND(100 * late_rate, 1) AS late_pct, ROUND(100 * handover_miss_rate, 1) AS handover_miss_pct,
       ROUND(avg_handling_days, 1) AS handling_days, ROUND(avg_review, 2) AS avg_review,
       NTILE(4) OVER (ORDER BY late_rate DESC) AS late_quartile
FROM s ORDER BY late_rate DESC LIMIT 10;

-- Q13. Concentration: share of all late orders caused by the worst 10% of sellers (100+ orders)
WITH s AS (
  SELECT seller_id, COUNT(*) AS orders, SUM(is_late) AS late_orders, AVG(is_late) AS late_rate
  FROM delivered GROUP BY seller_id HAVING COUNT(*) >= 100
),
r AS (SELECT *, NTILE(10) OVER (ORDER BY late_rate DESC) AS decile FROM s)
SELECT CASE WHEN decile = 1 THEN 'Worst 10% of sellers' ELSE 'Other 90%' END AS group_name,
       COUNT(*) AS sellers, SUM(orders) AS orders, SUM(late_orders) AS late_orders,
       ROUND(100.0 * SUM(late_orders) / SUM(orders), 1) AS late_pct
FROM r GROUP BY 1;
