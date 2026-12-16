-- Weekly facts for the RCA assistant (UCI Online Retail, Dec 2010 to Dec 2011).
-- One row per week (weeks start Monday). Each row carries the numbers the
-- n8n workflow needs to explain a revenue swing: volume, order value,
-- country mix, customer concentration, single large orders and cancellations.
CREATE OR REPLACE TABLE lines AS
SELECT
  InvoiceNo                                   AS invoice,
  StockCode                                   AS sku,
  Description                                 AS item,
  Quantity                                    AS qty,
  UnitPrice                                   AS price,
  Quantity * UnitPrice                        AS revenue,
  CustomerID                                  AS customer,
  Country                                     AS country,
  strptime(InvoiceDate, '%m/%d/%Y %H:%M')     AS ts,
  date_trunc('week', strptime(InvoiceDate, '%m/%d/%Y %H:%M'))::DATE AS week,
  starts_with(InvoiceNo, 'C')                 AS is_cancel
FROM read_csv('data/online_retail_uci.csv', header = true, all_varchar = true,
              types = {'Quantity': 'INTEGER', 'UnitPrice': 'DOUBLE'});

-- Sales: valid, positive lines only
CREATE OR REPLACE VIEW sales AS
SELECT * FROM lines WHERE NOT is_cancel AND qty > 0 AND price > 0;

CREATE OR REPLACE TABLE wk AS
SELECT week,
       round(sum(revenue), 2)          AS revenue,
       count(DISTINCT invoice)         AS orders,
       count(DISTINCT customer)        AS customers,
       count(DISTINCT CAST(ts AS DATE)) AS trading_days
FROM sales GROUP BY week;

CREATE OR REPLACE TABLE wk_country AS
SELECT week, country, round(sum(revenue), 2) AS revenue, count(DISTINCT invoice) AS orders
FROM sales GROUP BY week, country;

-- Largest customer each week (guest checkouts without an ID are excluded)
CREATE OR REPLACE TABLE wk_top_customer AS
SELECT week, customer, country, revenue FROM (
  SELECT week, customer, any_value(country) AS country, round(sum(revenue), 2) AS revenue,
         row_number() OVER (PARTITION BY week ORDER BY sum(revenue) DESC) AS rn
  FROM sales WHERE customer IS NOT NULL GROUP BY week, customer) WHERE rn = 1;

-- Largest single order each week, with its biggest line
CREATE OR REPLACE TABLE wk_top_order AS
WITH o AS (
  SELECT week, invoice, any_value(customer) AS customer, any_value(country) AS country,
         round(sum(revenue), 2) AS revenue,
         arg_max(item, revenue) AS top_item, max(qty) AS top_qty,
         row_number() OVER (PARTITION BY week ORDER BY sum(revenue) DESC) AS rn
  FROM sales GROUP BY week, invoice)
SELECT * EXCLUDE rn FROM o WHERE rn = 1;

-- Cancellations: total value and the largest cancelled order
CREATE OR REPLACE TABLE wk_cancel AS
WITH c AS (
  SELECT week, invoice, any_value(customer) AS customer, round(-sum(revenue), 2) AS value,
         arg_min(item, revenue) AS top_item
  FROM lines WHERE is_cancel GROUP BY week, invoice)
SELECT week, round(sum(value), 2) AS cancel_value, count(*) AS cancel_orders,
       arg_max(invoice, value) AS top_cancel_invoice, max(value) AS top_cancel_value,
       arg_max(top_item, value) AS top_cancel_item, arg_max(customer, value) AS top_cancel_customer
FROM c GROUP BY week;

-- Customer whose spend rose (or fell) most against their own previous 4 weeks
CREATE OR REPLACE TABLE cust_week AS
SELECT w.week, c.customer, coalesce(s.revenue, 0) AS revenue
FROM (SELECT DISTINCT week FROM sales) w
CROSS JOIN (SELECT DISTINCT customer FROM sales WHERE customer IS NOT NULL) c
LEFT JOIN (SELECT week, customer, sum(revenue) AS revenue FROM sales WHERE customer IS NOT NULL GROUP BY 1, 2) s
  USING (week, customer);

CREATE OR REPLACE TABLE wk_customer_swing AS
WITH x AS (
  SELECT week, customer, revenue,
         avg(revenue) OVER (PARTITION BY customer ORDER BY week ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) AS base
  FROM cust_week)
SELECT week, customer, round(revenue, 2) AS revenue, round(base, 2) AS base, round(revenue - base, 2) AS swing
FROM (SELECT *, row_number() OVER (PARTITION BY week ORDER BY abs(revenue - base) DESC) AS rn FROM x WHERE base IS NOT NULL)
WHERE rn = 1;

-- Revenue from first-time customers and from guest checkouts (no customer ID)
CREATE OR REPLACE TABLE wk_mix AS
WITH f AS (SELECT customer, min(week) AS first_week FROM sales WHERE customer IS NOT NULL GROUP BY 1)
SELECT s.week,
       round(sum(CASE WHEN s.customer IS NOT NULL AND f.first_week = s.week THEN revenue ELSE 0 END), 2) AS new_customer_revenue,
       round(sum(CASE WHEN s.customer IS NULL THEN revenue ELSE 0 END), 2) AS guest_revenue
FROM sales s LEFT JOIN f USING (customer) GROUP BY 1;
