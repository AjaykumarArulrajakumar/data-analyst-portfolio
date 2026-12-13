# Portfolio case studies: solution pack

Full write-up, findings and recommendations: the "Portfolio Case Studies: Solutions and Findings" doc.

## Folders
- sql/      One script per project, PostgreSQL syntax (load step written for DuckDB)
- python/   run_sql.py runs any script; pX_*.py scripts run the statistics and draw the charts
- results/  Output of every SQL query, as plain text
- charts/   10 charts used for the findings (PNG)

## How to rerun
1. Put the 10 project CSV files in this folder (next to README.md).
2. pip install duckdb pandas scipy matplotlib
3. From this folder:
   python python/run_sql.py sql/p3_payments_churn.sql
   python python/p3_stats_charts.py
   (same pattern for p1, p2, p4, p5)

## Running the SQL in PostgreSQL instead
Replace each read_csv_auto(...) load line with CREATE TABLE plus \copy ... CSV HEADER.
Swap QUANTILE_CONT for PERCENTILE_CONT(...) WITHIN GROUP (ORDER BY ...), strptime for TO_TIMESTAMP,
and TRY_CAST for a CASE with a numeric check. Comments in each script mark these lines.

## Real vs synthetic data
Real: flights_nyc2013, online_retail_uci, scms_pharma_shipments, food_delivery_real.
Synthetic, with planted patterns: paypal_*, dominos_delivery_orders, indigo_flight_delays,
supplychain_inventory_demand, supplychain_supplier_shipments.
