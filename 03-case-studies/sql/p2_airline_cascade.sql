-- Project 2: Airline delay cascade and schedule resilience
-- Engine: PostgreSQL syntax. Load step is DuckDB.

-- LOAD
CREATE OR REPLACE TABLE flights AS
SELECT * FROM read_csv_auto('flights_nyc2013.csv', nullstr='NA');
-- PostgreSQL: \copy flights FROM 'flights_nyc2013.csv' CSV HEADER NULL 'NA';

-- Q1. Data quality: rows, cancelled (no dep_time), missing tailnum
SELECT COUNT(*) AS rows,
       SUM(CASE WHEN dep_time IS NULL THEN 1 ELSE 0 END) AS cancelled,
       SUM(CASE WHEN tailnum IS NULL THEN 1 ELSE 0 END) AS no_tailnum
FROM flights;

-- Q2. Cascade curve: average departure delay and % delayed 15+ min by scheduled hour
SELECT hour,
       COUNT(*) AS flights,
       ROUND(AVG(dep_delay), 1) AS avg_dep_delay,
       ROUND(100.0 * AVG(CASE WHEN dep_delay >= 15 THEN 1 ELSE 0 END), 1) AS pct_delayed_15
FROM flights WHERE dep_delay IS NOT NULL
GROUP BY hour ORDER BY hour;

-- Q3. Delay by leg of day (ROW_NUMBER over aircraft and date)
WITH legs AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY tailnum, year, month, day ORDER BY sched_dep_time) AS leg
  FROM flights WHERE tailnum IS NOT NULL AND dep_delay IS NOT NULL
)
SELECT CASE WHEN leg >= 4 THEN '4+' ELSE CAST(leg AS VARCHAR) END AS leg_of_day,
       COUNT(*) AS flights,
       ROUND(AVG(dep_delay), 1) AS avg_dep_delay,
       ROUND(100.0 * AVG(CASE WHEN dep_delay >= 15 THEN 1 ELSE 0 END), 1) AS pct_delayed_15
FROM legs GROUP BY 1 ORDER BY 1;

-- Q4. Propagation: previous leg's arrival delay vs this leg's departure delay (LAG, two CTEs)
WITH ordered AS (
  SELECT tailnum, year, month, day, sched_dep_time, dep_delay, arr_delay,
         LAG(arr_delay) OVER (PARTITION BY tailnum, year, month, day ORDER BY sched_dep_time) AS prev_arr_delay
  FROM flights WHERE tailnum IS NOT NULL AND dep_delay IS NOT NULL
),
paired AS (
  SELECT * FROM ordered WHERE prev_arr_delay IS NOT NULL
)
SELECT CASE WHEN prev_arr_delay <= 0 THEN 'a. Prev leg on time or early'
            WHEN prev_arr_delay < 15 THEN 'b. Prev leg 1-14 min late'
            WHEN prev_arr_delay < 60 THEN 'c. Prev leg 15-59 min late'
            ELSE 'd. Prev leg 60+ min late' END AS prev_leg_status,
       COUNT(*) AS flights,
       ROUND(AVG(dep_delay), 1) AS avg_dep_delay,
       ROUND(100.0 * AVG(CASE WHEN dep_delay >= 15 THEN 1 ELSE 0 END), 1) AS pct_delayed_15
FROM paired GROUP BY 1 ORDER BY 1;

-- Q5. Correlation between previous arrival delay and next departure delay
WITH ordered AS (
  SELECT dep_delay,
         LAG(arr_delay) OVER (PARTITION BY tailnum, year, month, day ORDER BY sched_dep_time) AS prev_arr_delay
  FROM flights WHERE tailnum IS NOT NULL AND dep_delay IS NOT NULL
)
SELECT COUNT(*) AS pairs, ROUND(CORR(prev_arr_delay, dep_delay), 3) AS correlation
FROM ordered WHERE prev_arr_delay IS NOT NULL;

-- Q6. Origin airports
SELECT origin, COUNT(*) AS flights, ROUND(AVG(dep_delay), 1) AS avg_dep_delay,
       ROUND(100.0 * AVG(CASE WHEN dep_delay >= 15 THEN 1 ELSE 0 END), 1) AS pct_delayed_15
FROM flights WHERE dep_delay IS NOT NULL GROUP BY origin ORDER BY avg_dep_delay DESC;

-- Q7. Carriers (min 1,000 flights)
SELECT carrier, COUNT(*) AS flights, ROUND(AVG(dep_delay), 1) AS avg_dep_delay,
       ROUND(100.0 * AVG(CASE WHEN dep_delay >= 15 THEN 1 ELSE 0 END), 1) AS pct_delayed_15
FROM flights WHERE dep_delay IS NOT NULL GROUP BY carrier HAVING COUNT(*) >= 1000
ORDER BY avg_dep_delay DESC;

-- Q8. Worst-case route reliability: 90th percentile departure delay (min 1,000 flights)
SELECT origin || '-' || dest AS route, COUNT(*) AS flights,
       ROUND(AVG(dep_delay), 1) AS avg_dep_delay,
       QUANTILE_CONT(dep_delay, 0.9) AS p90_dep_delay
FROM flights WHERE dep_delay IS NOT NULL
GROUP BY 1 HAVING COUNT(*) >= 1000 ORDER BY p90_dep_delay DESC LIMIT 10;
-- PostgreSQL: PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY dep_delay)

-- Q9. Month seasonality
SELECT month, COUNT(*) AS flights, ROUND(AVG(dep_delay), 1) AS avg_dep_delay
FROM flights WHERE dep_delay IS NOT NULL GROUP BY month ORDER BY month;
