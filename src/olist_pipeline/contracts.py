"""Columns used by Silver. Bronze retains every source CSV column."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Column:
    name: str
    kind: str = "text"
    required: bool = True


@dataclass(frozen=True)
class Table:
    keys: tuple[str, ...]
    columns: tuple[Column, ...]

    def filename(self, name: str) -> str:
        if name == "category_translation":
            return "product_category_name_translation.csv"
        return f"olist_{name}_dataset.csv"


TABLES = {
    "geolocation": Table(
        ("observation_id",),
        (
            Column("geolocation_zip_code_prefix", "zip"),
            Column("geolocation_lat", "latitude"),
            Column("geolocation_lng", "longitude"),
            Column("geolocation_city", "city"),
            Column("geolocation_state", "state"),
        ),
    ),
    "category_translation": Table(
        ("product_category_name",),
        (
            Column("product_category_name", "label"),
            Column("product_category_name_english", "label"),
        ),
    ),
    "customers": Table(
        ("customer_id",),
        (
            Column("customer_id"),
            Column("customer_unique_id"),
            Column("customer_zip_code_prefix", "zip"),
            Column("customer_city", "city"),
            Column("customer_state", "state"),
        ),
    ),
    "sellers": Table(
        ("seller_id",),
        (
            Column("seller_id"),
            Column("seller_zip_code_prefix", "zip"),
            Column("seller_city", "city"),
            Column("seller_state", "state"),
        ),
    ),
    "products": Table(
        ("product_id",),
        (Column("product_id"), Column("product_category_name", "label", False)),
    ),
    "orders": Table(
        ("order_id",),
        (
            Column("order_id"),
            Column("customer_id"),
            Column("order_status", "status"),
            Column("order_purchase_timestamp", "timestamp"),
            Column("order_approved_at", "timestamp", False),
            Column("order_delivered_carrier_date", "timestamp", False),
            Column("order_delivered_customer_date", "timestamp", False),
            Column("order_estimated_delivery_date", "timestamp", False),
        ),
    ),
    "order_items": Table(
        ("order_id", "order_item_id"),
        (
            Column("order_id"),
            Column("order_item_id", "integer"),
            Column("product_id"),
            Column("seller_id"),
            Column("shipping_limit_date", "timestamp", False),
            Column("price", "money"),
            Column("freight_value", "money"),
        ),
    ),
    "order_payments": Table(
        ("order_id", "payment_sequential"),
        (
            Column("order_id"),
            Column("payment_sequential", "integer"),
            Column("payment_type", "label"),
            Column("payment_installments", "nonnegative"),
            Column("payment_value", "money"),
        ),
    ),
    "order_reviews": Table(
        ("order_id", "review_id"),
        (
            Column("order_id"),
            Column("review_id"),
            Column("review_score", "score"),
            Column("review_creation_date", "timestamp", False),
            Column("review_answer_timestamp", "timestamp", False),
        ),
    ),
}
