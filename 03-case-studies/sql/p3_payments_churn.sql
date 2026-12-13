-- Project 3: Payment failures and churn risk
-- Engine: PostgreSQL syntax. Load step below is DuckDB; PostgreSQL equivalent in comments.

-- LOAD (DuckDB)
CREATE OR REPLACE TABLE transactions AS SELECT * FROM read_csv_auto('paypal_transactions.csv');
CREATE OR REPLACE TABLE users AS SELECT * FROM read_csv_auto('paypal_users.csv');
-- PostgreSQL: CREATE TABLE transactions (...); \copy transactions FROM 'paypal_transactions.csv' CSV HEADER;

-- Q1. Overall failure rate
SELECT COUNT(*) AS txns,
       SUM(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END) AS failed,
       ROUND(100.0 * AVG(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END), 2) AS failure_rate_pct
FROM transactions;

-- Q2. Failure rate by transaction type
SELECT txn_type, COUNT(*) AS txns,
       ROUND(100.0 * AVG(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END), 2) AS failure_rate_pct
FROM transactions GROUP BY txn_type ORDER BY failure_rate_pct DESC;

-- Q3. Failure rate by payment method
SELECT payment_method, COUNT(*) AS txns,
       ROUND(100.0 * AVG(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END), 2) AS failure_rate_pct
FROM transactions GROUP BY payment_method ORDER BY failure_rate_pct DESC;

-- Q4. Worst corridors: country x transaction type (min 200 txns)
SELECT country, txn_type, COUNT(*) AS txns,
       ROUND(100.0 * AVG(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END), 2) AS failure_rate_pct
FROM transactions GROUP BY country, txn_type HAVING COUNT(*) >= 200
ORDER BY failure_rate_pct DESC LIMIT 8;

-- Q5. Failure reasons split into fixable vs external
SELECT failure_reason,
       CASE WHEN failure_reason IN ('Gateway Timeout', 'False Fraud Flag') THEN 'Fixable (internal)'
            ELSE 'External' END AS fix_class,
       COUNT(*) AS failures,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct
FROM transactions WHERE status = 'Failed'
GROUP BY failure_reason ORDER BY failures DESC;

-- Q6. Churn cohort: users bucketed by number of failures
WITH user_fail AS (
  SELECT user_id, SUM(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END) AS fails
  FROM transactions GROUP BY user_id
)
SELECT CASE WHEN f.fails = 0 THEN '0 failures'
            WHEN f.fails = 1 THEN '1 failure'
            ELSE '2+ failures' END AS cohort,
       COUNT(*) AS users,
       SUM(u.is_churned) AS churned,
       ROUND(100.0 * AVG(u.is_churned), 1) AS churn_rate_pct
FROM user_fail f JOIN users u USING (user_id)
GROUP BY 1 ORDER BY 1;

-- Q7. Revenue at risk: fee revenue held by churned users, by cohort
WITH user_fail AS (
  SELECT user_id, SUM(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END) AS fails,
         SUM(fee_revenue_usd) AS fee_rev
  FROM transactions GROUP BY user_id
)
SELECT CASE WHEN fails >= 2 THEN '2+ failures' ELSE '0-1 failures' END AS cohort,
       ROUND(SUM(fee_rev), 2) AS total_fee_rev,
       ROUND(SUM(CASE WHEN u.is_churned = 1 THEN fee_rev ELSE 0 END), 2) AS churned_fee_rev
FROM user_fail f JOIN users u USING (user_id) GROUP BY 1;

-- Q8. High-value transactions (> $800): failure rate and fee revenue lost
SELECT CASE WHEN amount_usd > 800 THEN 'Above $800' ELSE '$800 or less' END AS band,
       COUNT(*) AS txns,
       ROUND(100.0 * AVG(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END), 2) AS failure_rate_pct,
       ROUND(SUM(CASE WHEN status = 'Failed'
                 THEN amount_usd * CASE WHEN txn_type = 'International' THEN 0.044 ELSE 0.029 END
                 ELSE 0 END), 2) AS lost_fee_usd
FROM transactions GROUP BY 1;

-- Q9. Lost fee revenue from fixable failures (sizing the engineering fix)
SELECT failure_reason, COUNT(*) AS failures,
       ROUND(SUM(amount_usd * CASE WHEN txn_type = 'International' THEN 0.044 ELSE 0.029 END), 2) AS lost_fee_usd
FROM transactions
WHERE status = 'Failed' AND failure_reason IN ('Gateway Timeout', 'False Fraud Flag')
GROUP BY failure_reason ORDER BY lost_fee_usd DESC;
