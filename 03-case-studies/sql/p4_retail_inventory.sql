-- Project 4: Retail demand and inventory optimization
-- Engine: PostgreSQL syntax. Load step is DuckDB.

-- LOAD
CREATE OR REPLACE TABLE retail_raw AS
SELECT * FROM read_csv_auto('online_retail_uci.csv', all_varchar=true);
CREATE OR REPLACE TABLE inv AS SELECT * FROM read_csv_auto('supplychain_inventory_demand.csv');

-- Q1. Cleaning audit: what gets removed and why
SELECT COUNT(*) AS raw_rows,
       SUM(CASE WHEN InvoiceNo LIKE 'C%' THEN 1 ELSE 0 END) AS cancelled,
       SUM(CASE WHEN CAST(Quantity AS INTEGER) <= 0 THEN 1 ELSE 0 END) AS non_positive_qty,
       SUM(CASE WHEN CAST(UnitPrice AS DOUBLE) <= 0 THEN 1 ELSE 0 END) AS zero_price,
       SUM(CASE WHEN CustomerID IS NULL THEN 1 ELSE 0 END) AS no_customer
FROM retail_raw;

-- Clean table: valid sales lines only (customer-level work filters CustomerID later)
CREATE OR REPLACE TABLE sales AS
SELECT InvoiceNo, StockCode, Description,
       CAST(Quantity AS INTEGER) AS qty,
       CAST(UnitPrice AS DOUBLE) AS price,
       CAST(Quantity AS INTEGER) * CAST(UnitPrice AS DOUBLE) AS revenue,
       strptime(InvoiceDate, '%m/%d/%Y %H:%M') AS ts,
       CAST(CAST(CustomerID AS DOUBLE) AS INTEGER) AS customer_id, Country
FROM retail_raw
WHERE InvoiceNo NOT LIKE 'C%'
  AND CAST(Quantity AS INTEGER) > 0
  AND CAST(UnitPrice AS DOUBLE) > 0
  AND StockCode NOT IN ('POST', 'DOT', 'M', 'BANK CHARGES', 'AMAZONFEE', 'CRUK', 'D', 'S', 'B', 'PADS', 'C2');
-- PostgreSQL: TO_TIMESTAMP(InvoiceDate, 'MM/DD/YYYY HH24:MI')

-- Q2. Clean table summary
SELECT COUNT(*) AS clean_rows, COUNT(DISTINCT StockCode) AS skus,
       COUNT(DISTINCT customer_id) AS customers, ROUND(SUM(revenue), 0) AS revenue_gbp,
       MIN(ts) AS first_sale, MAX(ts) AS last_sale
FROM sales;

-- Q3. ABC analysis with cumulative revenue share (window function)
WITH sku AS (
  SELECT StockCode, SUM(revenue) AS rev FROM sales GROUP BY StockCode
),
ranked AS (
  SELECT StockCode, rev,
         SUM(rev) OVER (ORDER BY rev DESC ROWS UNBOUNDED PRECEDING) / SUM(rev) OVER () AS cum_share
  FROM sku
)
SELECT CASE WHEN cum_share <= 0.80 THEN 'A' WHEN cum_share <= 0.95 THEN 'B' ELSE 'C' END AS abc_class,
       COUNT(*) AS skus,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_skus,
       ROUND(100.0 * SUM(rev) / SUM(SUM(rev)) OVER (), 1) AS pct_of_revenue
FROM ranked GROUP BY 1 ORDER BY 1;

-- Q4. Monthly seasonality (complete months only: Dec 2010 to Nov 2011)
SELECT strftime(ts, '%Y-%m') AS month, COUNT(DISTINCT InvoiceNo) AS orders,
       ROUND(SUM(revenue), 0) AS revenue_gbp
FROM sales WHERE ts < '2011-12-01' GROUP BY 1 ORDER BY 1;

-- Q5. RFM segmentation with NTILE (snapshot = day after last sale)
WITH base AS (
  SELECT customer_id,
         DATE_DIFF('day', MAX(ts), TIMESTAMP '2011-12-10') AS recency_days,
         COUNT(DISTINCT InvoiceNo) AS frequency,
         SUM(revenue) AS monetary
  FROM sales WHERE customer_id IS NOT NULL GROUP BY customer_id
),
scored AS (
  SELECT *, NTILE(4) OVER (ORDER BY recency_days DESC) AS r,
            NTILE(4) OVER (ORDER BY frequency) AS f,
            NTILE(4) OVER (ORDER BY monetary) AS m
  FROM base
)
SELECT CASE WHEN r >= 3 AND f >= 3 AND m >= 3 THEN '1. Champions'
            WHEN r >= 3 AND f >= 2 THEN '2. Loyal / growing'
            WHEN r <= 2 AND f >= 3 THEN '3. At risk (were frequent)'
            WHEN r = 1 AND f <= 2 THEN '5. Lost'
            ELSE '4. Needs attention' END AS segment,
       COUNT(*) AS customers,
       ROUND(AVG(recency_days), 0) AS avg_recency,
       ROUND(AVG(frequency), 1) AS avg_orders,
       ROUND(SUM(monetary), 0) AS revenue_gbp,
       ROUND(100.0 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 1) AS pct_revenue
FROM scored GROUP BY 1 ORDER BY 1;

-- Q6. Top countries outside the UK
SELECT Country, ROUND(SUM(revenue), 0) AS revenue_gbp FROM sales
WHERE Country <> 'United Kingdom' GROUP BY Country ORDER BY revenue_gbp DESC LIMIT 5;

-- Q7. Synthetic inventory: stockout rate by category
SELECT category, COUNT(*) AS sku_weeks,
       ROUND(100.0 * AVG(stockout_flag), 1) AS stockout_rate_pct,
       SUM(lost_sales_units) AS lost_units,
       ROUND(SUM(lost_sales_units * unit_cost_inr), 0) AS lost_value_inr
FROM inv GROUP BY category ORDER BY lost_value_inr DESC;

-- Q8. Worst 10 SKU-warehouse pairs by lost value
SELECT sku_id, warehouse, category, lead_time_days,
       ROUND(100.0 * AVG(stockout_flag), 1) AS stockout_rate_pct,
       SUM(lost_sales_units) AS lost_units,
       ROUND(SUM(lost_sales_units * unit_cost_inr), 0) AS lost_value_inr
FROM inv GROUP BY sku_id, warehouse, category, lead_time_days
ORDER BY lost_value_inr DESC LIMIT 10;

-- Q9. Stockout rate by lead time
SELECT lead_time_days, COUNT(DISTINCT sku_id) AS skus,
       ROUND(100.0 * AVG(stockout_flag), 1) AS stockout_rate_pct
FROM inv GROUP BY lead_time_days ORDER BY lead_time_days;

-- Q10. Inventory turnover by category (units sold / average ending stock, 48 weeks)
SELECT category, SUM(units_sold) AS units_sold,
       ROUND(AVG(ending_stock), 0) AS avg_stock,
       ROUND(SUM(units_sold) * 1.0 / NULLIF(AVG(ending_stock), 0) / COUNT(DISTINCT sku_id || warehouse), 1) AS turns_48wk
FROM inv GROUP BY category ORDER BY turns_48wk;

-- Q11. Reorder point per SKU-warehouse (95% service): avg weekly demand x L + 1.65 x sd x sqrt(L)
WITH d AS (
  SELECT sku_id, warehouse, lead_time_days / 7.0 AS lt_weeks,
         AVG(units_sold + lost_sales_units) AS avg_demand,
         STDDEV_SAMP(units_sold + lost_sales_units) AS sd_demand
  FROM inv GROUP BY sku_id, warehouse, lead_time_days
)
SELECT sku_id, warehouse, ROUND(lt_weeks, 1) AS lt_weeks,
       ROUND(avg_demand, 0) AS avg_weekly_demand, ROUND(sd_demand, 0) AS sd,
       ROUND(1.65 * sd_demand * SQRT(lt_weeks), 0) AS safety_stock,
       ROUND(avg_demand * lt_weeks + 1.65 * sd_demand * SQRT(lt_weeks), 0) AS reorder_point
FROM d ORDER BY avg_demand DESC LIMIT 20;
