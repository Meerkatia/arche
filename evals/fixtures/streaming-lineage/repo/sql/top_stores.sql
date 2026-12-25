CREATE OR REPLACE TABLE lake.shop.top_stores USING iceberg AS
SELECT store, paid FROM lake.shop.daily_sales WHERE paid > 100;
