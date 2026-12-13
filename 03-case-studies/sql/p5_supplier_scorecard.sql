-- Project 5: Supplier scorecard and transport mode analysis
-- Engine: PostgreSQL syntax. Load step is DuckDB.

-- LOAD
CREATE OR REPLACE TABLE scms_raw AS SELECT * FROM read_csv_auto('scms_pharma_shipments.csv', all_varchar=true);
CREATE OR REPLACE TABLE ship AS SELECT * FROM read_csv_auto('supplychain_supplier_shipments.csv');

-- Clean SCMS: parse dates, numeric freight, drop missing mode
CREATE OR REPLACE TABLE scms AS
SELECT ID, Country, Vendor, "Shipment Mode" AS mode,
       TRY_STRPTIME("Scheduled Delivery Date", '%d-%m-%Y') AS sched_date,
       TRY_STRPTIME("Delivered to Client Date", '%d-%m-%Y') AS deliv_date,
       TRY_CAST("Line Item Value" AS DOUBLE) AS item_value,
       TRY_CAST("Freight Cost (USD)" AS DOUBLE) AS freight_usd,
       TRY_CAST("Weight (Kilograms)" AS DOUBLE) AS weight_kg
FROM scms_raw WHERE "Shipment Mode" IS NOT NULL AND "Shipment Mode" <> 'N/A';
-- PostgreSQL: TO_DATE(col, 'DD-MM-YYYY'), and a CASE with a numeric regex in place of TRY_CAST

-- Q1. Cleaning audit
SELECT (SELECT COUNT(*) FROM scms_raw) AS raw_rows, COUNT(*) AS with_mode,
       SUM(CASE WHEN sched_date IS NULL OR deliv_date IS NULL THEN 1 ELSE 0 END) AS bad_dates,
       SUM(CASE WHEN freight_usd IS NULL THEN 1 ELSE 0 END) AS freight_not_numeric
FROM scms;

-- Q2. On-time rate and average delay by mode (delay = delivered - scheduled, days)
SELECT mode, COUNT(*) AS shipments,
       ROUND(100.0 * AVG(CASE WHEN deliv_date <= sched_date THEN 1 ELSE 0 END), 1) AS on_time_pct,
       ROUND(AVG(DATE_DIFF('day', sched_date, deliv_date)), 1) AS avg_delay_days,
       ROUND(AVG(CASE WHEN deliv_date > sched_date THEN DATE_DIFF('day', sched_date, deliv_date) END), 1) AS avg_days_late_when_late
FROM scms WHERE sched_date IS NOT NULL AND deliv_date IS NOT NULL
GROUP BY mode ORDER BY on_time_pct;

-- Q3. Freight cost as % of item value, and per kg, by mode (numeric freight only)
SELECT mode, COUNT(*) AS shipments,
       ROUND(100.0 * MEDIAN(freight_usd / NULLIF(item_value, 0)), 1) AS median_freight_pct_of_value,
       ROUND(MEDIAN(freight_usd / NULLIF(weight_kg, 0)), 2) AS median_usd_per_kg
FROM scms WHERE freight_usd > 0 AND item_value > 0
GROUP BY mode ORDER BY median_freight_pct_of_value DESC;

-- Q4. Countries with the lowest on-time rate (min 100 shipments)
SELECT Country, COUNT(*) AS shipments,
       ROUND(100.0 * AVG(CASE WHEN deliv_date <= sched_date THEN 1 ELSE 0 END), 1) AS on_time_pct
FROM scms WHERE sched_date IS NOT NULL AND deliv_date IS NOT NULL
GROUP BY Country HAVING COUNT(*) >= 100 ORDER BY on_time_pct LIMIT 8;

-- Q5. Vendors (min 50 shipments): on-time rate and median freight share
SELECT Vendor, COUNT(*) AS shipments,
       ROUND(100.0 * AVG(CASE WHEN deliv_date <= sched_date THEN 1 ELSE 0 END), 1) AS on_time_pct,
       ROUND(100.0 * MEDIAN(CASE WHEN freight_usd > 0 AND item_value > 0 THEN freight_usd / item_value END), 1) AS median_freight_pct
FROM scms WHERE sched_date IS NOT NULL AND deliv_date IS NOT NULL
GROUP BY Vendor HAVING COUNT(*) >= 50 ORDER BY on_time_pct LIMIT 10;

-- Q6. Synthetic: weighted supplier scorecard (50% on-time, 30% quality, 20% cost)
WITH s AS (
  SELECT supplier_id, COUNT(*) AS shipments,
         AVG(on_time_flag) AS otd,
         SUM(defective_units) * 1.0 / SUM(order_qty) AS defect_rate,
         SUM(freight_cost_inr) * 1.0 / SUM(po_value_inr) AS freight_share
  FROM ship GROUP BY supplier_id
),
n AS (
  SELECT *,
    (otd - MIN(otd) OVER ()) / (MAX(otd) OVER () - MIN(otd) OVER ()) AS otd_n,
    (MAX(defect_rate) OVER () - defect_rate) / (MAX(defect_rate) OVER () - MIN(defect_rate) OVER ()) AS qual_n,
    (MAX(freight_share) OVER () - freight_share) / (MAX(freight_share) OVER () - MIN(freight_share) OVER ()) AS cost_n
  FROM s
)
SELECT supplier_id, shipments,
       ROUND(100 * otd, 1) AS on_time_pct, ROUND(100 * defect_rate, 2) AS defect_pct,
       ROUND(100 * freight_share, 2) AS freight_pct,
       ROUND(100 * (0.5 * otd_n + 0.3 * qual_n + 0.2 * cost_n), 1) AS score,
       RANK() OVER (ORDER BY 0.5 * otd_n + 0.3 * qual_n + 0.2 * cost_n DESC) AS rank
FROM n ORDER BY rank;

-- Q7. Suppliers in the bottom quartile on 2+ metrics
WITH s AS (
  SELECT supplier_id, AVG(on_time_flag) AS otd,
         SUM(defective_units) * 1.0 / SUM(order_qty) AS defect_rate,
         SUM(freight_cost_inr) * 1.0 / SUM(po_value_inr) AS freight_share
  FROM ship GROUP BY supplier_id
),
q AS (
  SELECT *, NTILE(4) OVER (ORDER BY otd) AS otd_q,
            NTILE(4) OVER (ORDER BY defect_rate DESC) AS def_q,
            NTILE(4) OVER (ORDER BY freight_share DESC) AS cost_q
  FROM s
)
SELECT supplier_id, ROUND(100 * otd, 1) AS on_time_pct, ROUND(100 * defect_rate, 2) AS defect_pct,
       (CASE WHEN otd_q = 1 THEN 1 ELSE 0 END + CASE WHEN def_q = 1 THEN 1 ELSE 0 END
        + CASE WHEN cost_q = 1 THEN 1 ELSE 0 END) AS bottom_quartile_count
FROM q WHERE (CASE WHEN otd_q = 1 THEN 1 ELSE 0 END + CASE WHEN def_q = 1 THEN 1 ELSE 0 END
              + CASE WHEN cost_q = 1 THEN 1 ELSE 0 END) >= 2
ORDER BY bottom_quartile_count DESC, on_time_pct;

-- Q8. Mode comparison (synthetic)
SELECT transport_mode, COUNT(*) AS shipments, ROUND(100.0 * AVG(on_time_flag), 1) AS on_time_pct,
       ROUND(AVG(actual_lead_days), 1) AS avg_lead_days,
       ROUND(100.0 * SUM(freight_cost_inr) / SUM(po_value_inr), 2) AS freight_pct
FROM ship GROUP BY transport_mode ORDER BY avg_lead_days;

-- Q9. Shock scenario: add 12 days to every Sea shipment; count promised-lead breaches
SELECT transport_mode, COUNT(*) AS shipments,
       SUM(CASE WHEN actual_lead_days > promised_lead_days THEN 1 ELSE 0 END) AS late_now,
       SUM(CASE WHEN actual_lead_days + CASE WHEN transport_mode = 'Sea' THEN 12 ELSE 0 END
                > promised_lead_days THEN 1 ELSE 0 END) AS late_after_shock
FROM ship GROUP BY transport_mode ORDER BY transport_mode;
