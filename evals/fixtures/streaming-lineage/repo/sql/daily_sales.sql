CREATE OR REPLACE TABLE lake.shop.daily_sales USING iceberg AS
SELECT o.store, sum(p.paid) AS paid
FROM lake.shop.orders_raw o
JOIN lake.shop.payments_raw p ON p.order_id = o.id
GROUP BY o.store;
