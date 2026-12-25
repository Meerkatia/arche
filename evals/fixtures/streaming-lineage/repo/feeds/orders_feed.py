import json

from confluent_kafka import Producer

from settings import ORDERS_TOPIC


def send(orders):
    producer = Producer({"bootstrap.servers": "localhost:9092"})
    for order in orders:
        producer.produce(ORDERS_TOPIC, key=str(order["id"]), value=json.dumps(order))
    producer.flush()
