from pyspark.sql import SparkSession

from settings import ALERTS_TOPIC

spark = SparkSession.builder.getOrCreate()


def publish(batch, batch_id):
    stores = spark.table("lake.ref.stores")
    joined = batch.join(stores, "store").where("amount > 1000")
    joined.write.format("kafka").option("topic", ALERTS_TOPIC).save()


spark.readStream.table("lake.shop.orders_raw").writeStream.foreachBatch(publish).start()
