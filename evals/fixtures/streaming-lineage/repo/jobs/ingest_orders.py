from pyspark.sql import SparkSession
from pyspark.sql import functions as F

import settings


def parse(raw):
    return raw.select(F.from_json(F.col("value").cast("string"), "id INT, store STRING, amount DOUBLE").alias("o")).select("o.*")


def main():
    spark = SparkSession.builder.appName("ingest-orders").getOrCreate()
    raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", "localhost:9092")
        .option("subscribe", settings.ORDERS_TOPIC)
        .load()
    )
    orders = parse(raw).filter("amount > 0")
    orders.writeStream.format("iceberg").outputMode("append").toTable(f"{settings.CATALOG}.shop.orders_raw").awaitTermination()


if __name__ == "__main__":
    main()
