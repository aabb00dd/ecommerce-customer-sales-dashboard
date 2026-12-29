# Data dictionary

Generated from version-controlled dbt descriptions and classifications. The data types describe the database columns. Published Gold source aliases point to the documented Gold models.

[Lineage](lineage.md) · [Access and retention](governance.md)

## dim_customers

One row per Olist customer ID; use customer_unique_id to count people across orders.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `customer_unique_id` | text | pseudonymous | Pseudonymous buyer ID used for cross-order customer counts and cohorts. |
| `customer_segment` | text | analytical | Segment computed from the buyer’s historical delivered-order count. |
| `customer_key` | text | pseudonymous | Warehouse copy of the pseudonymous source customer ID assigned to an order. |

## dim_date

One row per calendar day across complete order calendar years.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `year_month` | text | analytical | Year and month label for reporting and chronological grouping. |
| `date_day` | date | analytical | Individual calendar date in the continuous date dimension. |
| `year` | integer | analytical | Calendar year. |
| `quarter` | integer | analytical | Calendar quarter number. |
| `month_number` | integer | analytical | Calendar month number. |
| `month_start` | date | analytical | First calendar day of the month. |
| `weekday_number` | integer | analytical | ISO weekday number with Monday equal to 1. |

## dim_location

One row per observed Brazilian zip prefix, normalized city and state.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `zip_prefix` | text | location | Five-character Brazilian postal code prefix, padded with leading zeros. |
| `city` | text | location | Normalized municipality name. |
| `state` | text | location | Two-letter Brazilian state abbreviation. |
| `location_key` | text | location | Hash of the normalized zip prefix, city and state used for geography joins. |
| `country` | text | analytical | Country of the normalized location. |
| `latitude` | numeric | location | Latitude averaged over distinct valid observations for the location. |
| `longitude` | numeric | location | Longitude averaged over distinct valid observations for the location. |

## dim_products

One row per Olist product; translated, source, or unknown category.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `product_category` | text | analytical | Normalized English label, falling back to the source label or unknown. |
| `product_key` | text | analytical | Warehouse product business key. |

## dim_sellers

One row per seller with seller city, state and location reference.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `location_key` | text | location | Hash of the normalized zip prefix, city and state used for geography joins. |
| `seller_key` | text | pseudonymous | Warehouse copy of the pseudonymous seller ID. |
| `city` | text | location | Normalized municipality name. |
| `state` | text | location | Two-letter Brazilian state abbreviation. |

## dq_relationships

One row per unresolved child-parent link; a child may have multiple missing links.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `source_table` | text | analytical | Source table of the unresolved relationship. |
| `record_id` | text | pseudonymous | Natural key string of the unresolved record. |
| `missing_parent` | text | analytical | Missing dimension or fact reference required for publication. |

## fact_item_product_asof

Published line items with the product version known at purchase; items outside recorded history retain null version columns.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `product_version_key` | Derived | analytical | Optional surrogate version key for a point-in-time product join. |

## fact_order_items

One row per order and item sequence. Price plus freight in BRL.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `order_id` | text | pseudonymous | Pseudonymous source order ID. Joins the order to its item, payment and review records. |
| `product_key` | text | analytical | Warehouse product business key. |
| `seller_key` | text | pseudonymous | Warehouse copy of the pseudonymous seller ID. |
| `price` | numeric | financial | Line-item price in BRL before freight. |
| `freight_value` | numeric | financial | Line-item freight in BRL. |
| `item_revenue` | numeric | financial | Line-item price plus freight in BRL. |
| `customer_key` | text | pseudonymous | Warehouse copy of the pseudonymous source customer ID assigned to an order. |
| `location_key` | text | location | Hash of the normalized zip prefix, city and state used for geography joins. |
| `order_date` | date | analytical | Calendar date of the order purchase in source merchant time. |
| `order_item_id` | integer | analytical | Source line-item sequence within the order. |
| `order_status` | text | analytical | Normalized source order status. Revenue KPIs use delivered orders. |
| `shipping_limit_date` | timestamp without time zone | analytical | Source seller shipment deadline, when available. |

## fact_orders

One row per order with resolved customer, across all statuses.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `customer_key` | text | pseudonymous | Warehouse copy of the pseudonymous source customer ID assigned to an order. |
| `location_key` | text | location | Hash of the normalized zip prefix, city and state used for geography joins. |
| `order_date` | date | analytical | Calendar date of the order purchase in source merchant time. |
| `order_status` | text | analytical | Normalized source order status. Revenue KPIs use delivered orders. |
| `item_total` | numeric | financial | Order total in BRL from item price plus freight, with zero for orders without items. |
| `order_id` | text | pseudonymous | Pseudonymous source order ID. Joins the order to its item, payment and review records. |
| `order_purchase_timestamp` | timestamp without time zone | analytical | Historical merchant-local purchase timestamp without a time zone. |
| `order_approved_at` | timestamp without time zone | analytical | Historical timestamp when the order was approved, when available. |
| `order_delivered_carrier_date` | timestamp without time zone | analytical | Historical timestamp of handoff to the carrier, when available. |
| `order_delivered_customer_date` | timestamp without time zone | analytical | Historical timestamp of delivery, when available. |
| `order_estimated_delivery_date` | timestamp without time zone | analytical | Estimated delivery timestamp from the source. Reliability compares its calendar date. |
| `item_count` | bigint | analytical | Number of valid resolved line items on the order. |
| `delivery_days` | numeric | analytical | Elapsed days for delivered orders with valid purchase and delivery timestamps. |
| `delivered_on_time` | boolean | analytical | Calendar-date delivery flag for eligible orders. A null is ineligible. |
| `order_review_score` | numeric | analytical | Arithmetic mean of valid review scores for an order. |

## fact_payments

One row per order and payment sequence. Multiple methods and installments can coexist.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `order_id` | text | pseudonymous | Pseudonymous source order ID. Joins the order to its item, payment and review records. |
| `payment_value` | numeric | financial | Value in BRL of the individual payment or the sum in the reconciliation row. |
| `payment_type` | text | financial | Normalized payment method reported by the source. |
| `customer_key` | text | pseudonymous | Warehouse copy of the pseudonymous source customer ID assigned to an order. |
| `location_key` | text | location | Hash of the normalized zip prefix, city and state used for geography joins. |
| `order_date` | date | analytical | Calendar date of the order purchase in source merchant time. |
| `payment_sequential` | integer | financial | Source payment sequence within the order. |
| `order_status` | text | analytical | Normalized source order status. Revenue KPIs use delivered orders. |
| `payment_installments` | integer | financial | Nonnegative source installment count. |

## fact_reviews

One row per order and review ID. Review text is excluded from Gold.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `order_id` | text | pseudonymous | Pseudonymous source order ID. Joins the order to its item, payment and review records. |
| `review_score` | integer | analytical | Individual review response on a one-to-five scale. |
| `customer_key` | text | pseudonymous | Warehouse copy of the pseudonymous source customer ID assigned to an order. |
| `location_key` | text | location | Hash of the normalized zip prefix, city and state used for geography joins. |
| `order_date` | date | analytical | Calendar date of the order purchase in source merchant time. |
| `review_id` | text | pseudonymous | Pseudonymous review response ID, unique within an order. |
| `order_status` | text | analytical | Normalized source order status. Revenue KPIs use delivered orders. |
| `review_creation_date` | timestamp without time zone | analytical | Source timestamp when the review form was generated. |
| `review_answer_timestamp` | timestamp without time zone | analytical | Source timestamp when the review was submitted. |

## kpi_reconciliation

One-row observed totals for this release. Used by automated source reconciliation.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `orders` | bigint | aggregate | Count of published orders across all statuses. |
| `delivered_orders` | bigint | aggregate | Count of published orders marked delivered. |
| `delivered_orders_with_items` | bigint | aggregate | Delivered orders with at least one valid line item. |
| `timeliness_eligible` | bigint | aggregate | Delivered orders eligible for calendar-date timeliness evaluation. |
| `on_time_orders` | bigint | aggregate | Eligible delivered orders that met the calendar-date estimate. |
| `average_delivery_days` | numeric | aggregate | Mean elapsed delivery days among valid delivered records. |
| `average_order_review` | numeric | aggregate | Mean of per-order review averages for reviewed delivered orders. |
| `delivered_order_total` | numeric | aggregate | Sum of valid order item totals for delivered orders in BRL. |
| `items` | bigint | aggregate | Count of published line items across all order statuses. |
| `delivered_items` | bigint | aggregate | Count of published line items for delivered orders. |
| `delivered_revenue` | numeric | aggregate | Sum of delivered item prices and freight in BRL. |
| `payments` | bigint | aggregate | Count of published payment records across all order statuses. |
| `payment_value` | numeric | aggregate | Value in BRL of the individual payment or the sum in the reconciliation row. |
| `review_responses` | bigint | aggregate | Count of published valid review responses across all statuses. |

## stg_order_items

Ephemeral typed input used by downstream Gold models.


## stg_orders

Ephemeral typed input used by downstream Gold models.


## silver.category_translation

Portuguese-to-English product category lookup.

Input file: `product_category_name_translation.csv`.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `product_category_name` | text | analytical | Portuguese category label from the source. |
| `product_category_name_english` | text | analytical | English category label from the source translation. |
| `source_batch` | date | operational | Logical date of the batch that provided the current Silver value. |
| `source_row` | bigint | operational | One-based Bronze record locator within the source CSV data rows. |

## silver.customers

Typed order-customer identity and normalized customer geography.

Input file: `olist_customers_dataset.csv`.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `customer_id` | text | pseudonymous | Source customer ID assigned to an order. Multiple IDs can belong to the same buyer. |
| `customer_unique_id` | text | pseudonymous | Pseudonymous buyer ID used for cross-order customer counts and cohorts. |
| `customer_zip_code_prefix` | text | location | Normalized five-character prefix of the source Brazilian postal code. |
| `customer_city` | text | location | Normalized municipality for the source geography. |
| `customer_state` | text | location | Normalized two-letter Brazilian state for the source geography. |
| `source_batch` | date | operational | Logical date of the batch that provided the current Silver value. |
| `source_row` | bigint | operational | One-based Bronze record locator within the source CSV data rows. |

## silver.geolocation

Typed coordinate observations used to derive location centroids.

Input file: `olist_geolocation_dataset.csv`.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `geolocation_zip_code_prefix` | text | location | Normalized five-character prefix of the source Brazilian postal code. |
| `geolocation_lat` | numeric | location | Source latitude in decimal degrees, within geographic bounds. |
| `geolocation_lng` | numeric | location | Source longitude in decimal degrees, within geographic bounds. |
| `geolocation_city` | text | location | Normalized municipality for the source geography. |
| `geolocation_state` | text | location | Normalized two-letter Brazilian state for the source geography. |
| `observation_id` | text | analytical | Deterministic key used to deduplicate a validated geographic observation. |
| `source_batch` | date | operational | Logical date of the batch that provided the current Silver value. |
| `source_row` | bigint | operational | One-based Bronze record locator within the source CSV data rows. |

## silver.order_items

Typed item sequence, price, freight and seller and product references.

Input file: `olist_order_items_dataset.csv`.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `order_id` | text | pseudonymous | Pseudonymous source order ID. Joins the order to its item, payment and review records. |
| `order_item_id` | integer | analytical | Source line-item sequence within the order. |
| `product_id` | text | analytical | Source product business key. |
| `seller_id` | text | pseudonymous | Pseudonymous seller business key. |
| `shipping_limit_date` | timestamp without time zone | analytical | Source seller shipment deadline, when available. |
| `price` | numeric | financial | Line-item price in BRL before freight. |
| `freight_value` | numeric | financial | Line-item freight in BRL. |
| `source_batch` | date | operational | Logical date of the batch that provided the current Silver value. |
| `source_row` | bigint | operational | One-based Bronze record locator within the source CSV data rows. |

## silver.order_payments

Typed payment sequences, payment methods and installment counts.

Input file: `olist_order_payments_dataset.csv`.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `order_id` | text | pseudonymous | Pseudonymous source order ID. Joins the order to its item, payment and review records. |
| `payment_sequential` | integer | financial | Source payment sequence within the order. |
| `payment_type` | text | financial | Normalized payment method reported by the source. |
| `payment_installments` | integer | financial | Nonnegative source installment count. |
| `payment_value` | numeric | financial | Value in BRL of the individual payment or the sum in the reconciliation row. |
| `source_batch` | date | operational | Logical date of the batch that provided the current Silver value. |
| `source_row` | bigint | operational | One-based Bronze record locator within the source CSV data rows. |

## silver.order_reviews

Typed review IDs, scores and dates. Free text is retained only in Bronze.

Input file: `olist_order_reviews_dataset.csv`.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `order_id` | text | pseudonymous | Pseudonymous source order ID. Joins the order to its item, payment and review records. |
| `review_id` | text | pseudonymous | Pseudonymous review response ID, unique within an order. |
| `review_score` | integer | analytical | Individual review response on a one-to-five scale. |
| `review_creation_date` | timestamp without time zone | analytical | Source timestamp when the review form was generated. |
| `review_answer_timestamp` | timestamp without time zone | analytical | Source timestamp when the review was submitted. |
| `source_batch` | date | operational | Logical date of the batch that provided the current Silver value. |
| `source_row` | bigint | operational | One-based Bronze record locator within the source CSV data rows. |

## silver.orders

Typed order headers, lifecycle timestamps and status.

Input file: `olist_orders_dataset.csv`.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `order_id` | text | pseudonymous | Pseudonymous source order ID. Joins the order to its item, payment and review records. |
| `customer_id` | text | pseudonymous | Source customer ID assigned to an order. Multiple IDs can belong to the same buyer. |
| `order_status` | text | analytical | Normalized source order status. Revenue KPIs use delivered orders. |
| `order_purchase_timestamp` | timestamp without time zone | analytical | Historical merchant-local purchase timestamp without a time zone. |
| `order_approved_at` | timestamp without time zone | analytical | Historical timestamp when the order was approved, when available. |
| `order_delivered_carrier_date` | timestamp without time zone | analytical | Historical timestamp of handoff to the carrier, when available. |
| `order_delivered_customer_date` | timestamp without time zone | analytical | Historical timestamp of delivery, when available. |
| `order_estimated_delivery_date` | timestamp without time zone | analytical | Estimated delivery timestamp from the source. Reliability compares its calendar date. |
| `source_batch` | date | operational | Logical date of the batch that provided the current Silver value. |
| `source_row` | bigint | operational | One-based Bronze record locator within the source CSV data rows. |

## silver.products

Typed product business key and source category.

Input file: `olist_products_dataset.csv`.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `product_id` | text | analytical | Source product business key. |
| `product_category_name` | text | analytical | Portuguese category label from the source. |
| `source_batch` | date | operational | Logical date of the batch that provided the current Silver value. |
| `source_row` | bigint | operational | One-based Bronze record locator within the source CSV data rows. |

## silver.sellers

Typed seller business key and normalized seller geography.

Input file: `olist_sellers_dataset.csv`.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `seller_id` | text | pseudonymous | Pseudonymous seller business key. |
| `seller_zip_code_prefix` | text | location | Normalized five-character prefix of the source Brazilian postal code. |
| `seller_city` | text | location | Normalized municipality for the source geography. |
| `seller_state` | text | location | Normalized two-letter Brazilian state for the source geography. |
| `source_batch` | date | operational | Logical date of the batch that provided the current Silver value. |
| `source_row` | bigint | operational | One-based Bronze record locator within the source CSV data rows. |

## product_history

Category versions observed on successive warehouse runs. Historical fixture dates are simulated.

| Column | Type | Classification | Meaning |
|---|---|---|---|
| `product_key` | Derived | analytical | Natural product identifier from Olist. |
| `product_category` | Derived | analytical | Published normalized category label at the observation time. |
| `dbt_scd_id` | Derived | analytical | dbt-generated surrogate version key. |
| `dbt_valid_from` | Derived | analytical | Inclusive UTC warehouse observation time. |
| `dbt_valid_to` | Derived | analytical | Exclusive end time. A null value identifies the current record. |
