# ShopNest delivery performance deep dive

Real Olist (Brazil) marketplace data from the ShopNest Power BI capstone; 96,455 delivered orders, 2016 to 2018.
Write-up: "Project 5b" section of the Portfolio Case Studies: Solutions and Findings doc.

- sql/shopnest_delivery_deep_dive.sql   13 queries (PostgreSQL syntax, DuckDB load step)
- python/run_sql.py                     runs the SQL and saves results
- python/shopnest_stats_charts.py       dashboard reconciliation, significance tests, promise-date scenarios, 4 charts
- results/                              query output
- charts/                               4 PNG charts

Rerun: put the 9 ShopNest CSVs in a folder named data (names without the "Nexusgoods_" prefix),
then from data/: python ../python/run_sql.py ../sql/shopnest_delivery_deep_dive.sql
and python ../python/shopnest_stats_charts.py
