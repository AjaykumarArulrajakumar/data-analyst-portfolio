-- Project 1: Food delivery on-time promise
-- Engine: PostgreSQL syntax. Load step is DuckDB.

-- LOAD
CREATE OR REPLACE TABLE orders AS SELECT * FROM read_csv_auto('dominos_delivery_orders.csv');
CREATE OR REPLACE TABLE real_raw AS SELECT * FROM read_csv_auto('food_delivery_real.csv');

-- Real data: Haversine distance (km) as a feature
CREATE OR REPLACE TABLE real AS
SELECT *, TRIM(Type_of_order) AS order_type, TRIM(Type_of_vehicle) AS vehicle,
       2 * 6371 * ASIN(SQRT(
         POWER(SIN(RADIANS(Delivery_location_latitude - Restaurant_latitude) / 2), 2)
         + COS(RADIANS(Restaurant_latitude)) * COS(RADIANS(Delivery_location_latitude))
         * POWER(SIN(RADIANS(Delivery_location_longitude - Restaurant_longitude) / 2), 2))) AS distance_km
FROM real_raw;

-- Q1. Synthetic: late rate, average time and discount cost
SELECT COUNT(*) AS orders, ROUND(100.0 * AVG(is_late), 1) AS late_pct,
       ROUND(AVG(total_delivery_mins), 1) AS avg_mins, SUM(discount_given_inr) AS discount_inr
FROM orders;

-- Q2. Stage decomposition: late vs on-time orders
SELECT CASE WHEN is_late = 1 THEN 'Late' ELSE 'On time' END AS status, COUNT(*) AS orders,
       ROUND(AVG(prep_time_mins), 1) AS prep, ROUND(AVG(dispatch_wait_mins), 1) AS dispatch,
       ROUND(AVG(road_time_mins), 1) AS road, ROUND(AVG(total_delivery_mins), 1) AS total
FROM orders GROUP BY 1;

-- Q3. Late rate by hour of day
SELECT order_hour, COUNT(*) AS orders, ROUND(100.0 * AVG(is_late), 1) AS late_pct,
       ROUND(AVG(dispatch_wait_mins), 1) AS avg_dispatch
FROM orders GROUP BY order_hour ORDER BY order_hour;

-- Q4. Weekend vs weekday at peak hours (13, 19-21)
SELECT CASE WHEN order_day IN ('Sat', 'Sun') THEN 'Weekend' ELSE 'Weekday' END AS day_type,
       CASE WHEN order_hour IN (13, 19, 20, 21) THEN 'Peak' ELSE 'Off-peak' END AS slot,
       COUNT(*) AS orders, ROUND(100.0 * AVG(is_late), 1) AS late_pct,
       ROUND(AVG(dispatch_wait_mins), 1) AS avg_dispatch
FROM orders GROUP BY 1, 2 ORDER BY 1, 2;

-- Q5. Distance threshold
SELECT CASE WHEN distance_km < 2 THEN 'a. <2 km' WHEN distance_km < 4 THEN 'b. 2-4 km'
            WHEN distance_km < 6 THEN 'c. 4-6 km' WHEN distance_km < 8 THEN 'd. 6-8 km'
            ELSE 'e. 8+ km' END AS distance_band,
       COUNT(*) AS orders, ROUND(100.0 * AVG(is_late), 1) AS late_pct
FROM orders GROUP BY 1 ORDER BY 1;

-- Q6. Weather impact on road time
SELECT weather, COUNT(*) AS orders, ROUND(AVG(road_time_mins / distance_km), 2) AS mins_per_km,
       ROUND(100.0 * AVG(is_late), 1) AS late_pct
FROM orders GROUP BY weather ORDER BY mins_per_km;

-- Q7. Stores with the highest discount cost
SELECT store_id, city, COUNT(*) AS orders, ROUND(100.0 * AVG(is_late), 1) AS late_pct,
       SUM(discount_given_inr) AS discount_inr
FROM orders GROUP BY store_id, city ORDER BY discount_inr DESC LIMIT 5;

-- Q8. Real data: distance profile and outliers
SELECT COUNT(*) AS orders, ROUND(MEDIAN(distance_km), 1) AS median_km,
       SUM(CASE WHEN distance_km > 30 THEN 1 ELSE 0 END) AS over_30km,
       ROUND(AVG("Time_taken(min)"), 1) AS avg_mins
FROM real;

-- Q9. Real data: delivery time by distance band (orders within 30 km)
SELECT CASE WHEN distance_km < 5 THEN 'a. <5 km' WHEN distance_km < 10 THEN 'b. 5-10 km'
            WHEN distance_km < 15 THEN 'c. 10-15 km' ELSE 'd. 15+ km' END AS band,
       COUNT(*) AS orders, ROUND(AVG("Time_taken(min)"), 1) AS avg_mins
FROM real WHERE distance_km <= 30 GROUP BY 1 ORDER BY 1;

-- Q10. Real data: delivery time by rider rating band
SELECT CASE WHEN Delivery_person_Ratings < 4.5 THEN 'a. below 4.5'
            WHEN Delivery_person_Ratings < 4.8 THEN 'b. 4.5-4.7' ELSE 'c. 4.8+' END AS rating_band,
       COUNT(*) AS orders, ROUND(AVG("Time_taken(min)"), 1) AS avg_mins
FROM real WHERE Delivery_person_Ratings <= 5 GROUP BY 1 ORDER BY 1;

-- Q11. Real data: by vehicle and order type
SELECT vehicle, COUNT(*) AS orders, ROUND(AVG("Time_taken(min)"), 1) AS avg_mins
FROM real GROUP BY vehicle ORDER BY avg_mins DESC;
