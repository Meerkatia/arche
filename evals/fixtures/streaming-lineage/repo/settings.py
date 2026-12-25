import os

ORDERS_TOPIC = "shop.orders"
ALERTS_TOPIC = os.environ.get("ALERTS_TOPIC", "shop.alerts")
CATALOG = "lake"
