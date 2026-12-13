"""Join ShopNest reviews to delivery facts -> data/reviews_with_orders.csv (input for the pipeline).
Usage: python src/prepare_data.py <folder with the ShopNest CSVs>"""
import sys, duckdb
src = sys.argv[1]; con = duckdb.connect()
q = f"""
WITH r AS (
  SELECT review_id, order_id, CAST(review_score AS INT) AS score,
         TRIM(COALESCE(review_comment_title, '') || ' ' || COALESCE(review_comment_message, '')) AS text,
         TRY_STRPTIME(review_creation_date, '%d-%m-%Y %H:%M') AS created_at,
         ROW_NUMBER() OVER (PARTITION BY review_id ORDER BY review_answer_timestamp DESC) AS rn
  FROM read_csv_auto('{src}/order_reviews_dataset.csv', all_varchar=true, quote='"', escape='"')
),
o AS (
  SELECT order_id, customer_id,
         TRY_STRPTIME(order_delivered_customer_date, '%d-%m-%Y %H:%M') AS delivered_at,
         TRY_STRPTIME(order_estimated_delivery_date, '%d-%m-%Y %H:%M') AS promised_at
  FROM read_csv_auto('{src}/orders_dataset.csv', all_varchar=true)
),
c AS (SELECT customer_id, customer_state FROM read_csv_auto('{src}/customers_dataset.csv', all_varchar=true))
SELECT r.review_id, r.order_id, r.score, NULLIF(r.text, '') AS text, r.created_at, c.customer_state,
       CASE WHEN o.delivered_at IS NULL THEN NULL
            WHEN CAST(o.delivered_at AS DATE) > CAST(o.promised_at AS DATE) THEN 1 ELSE 0 END AS is_late,
       CASE WHEN o.delivered_at IS NULL THEN NULL
            ELSE DATE_DIFF('day', CAST(o.promised_at AS DATE), CAST(o.delivered_at AS DATE)) END AS days_vs_promise,
       CASE WHEN o.delivered_at IS NULL THEN 1 ELSE 0 END AS not_delivered
FROM r JOIN o USING (order_id) LEFT JOIN c USING (customer_id)
WHERE r.rn = 1
ORDER BY r.created_at
"""
df = con.execute(q).df()
df.to_csv("data/reviews_with_orders.csv", index=False)
print(f"{len(df):,} reviews, {df.text.notna().sum():,} with text, {df.created_at.min()} to {df.created_at.max()}")
