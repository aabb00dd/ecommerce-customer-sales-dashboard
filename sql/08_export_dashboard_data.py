import sqlite3
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "database" / "olist.db"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def export_query(conn: sqlite3.Connection, query: str, output_name: str) -> None:
    """Run a SQL query and export the result to data/processed."""
    output_path = PROCESSED_DIR / output_name
    df = pd.read_sql_query(query, conn)
    df.to_csv(output_path, index=False)

    print(f"Exported: {output_path}")
    print(f"Rows: {df.shape[0]}, Columns: {df.shape[1]}")
    print("-" * 60)


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}\n"
            "Run this first: python sql/01_create_database.py"
        )

    conn = sqlite3.connect(DB_PATH)

    # Check that the dashboard view exists
    view_check = pd.read_sql_query(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'view'
          AND name = 'dashboard_order_items';
        """,
        conn,
    )

    if view_check.empty:
        conn.close()
        raise ValueError(
            "The view 'dashboard_order_items' does not exist.\n"
            "Run this first: python sql/05_run_dashboard_view.py"
        )

    # 1. Full dashboard dataset
    export_query(
        conn,
        """
        SELECT *
        FROM dashboard_order_items;
        """,
        "olist_dashboard_data.csv",
    )

    # 2. Monthly revenue
    export_query(
        conn,
        """
        SELECT
            strftime('%Y-%m', order_purchase_timestamp) AS order_month,
            ROUND(SUM(item_revenue), 2) AS revenue,
            COUNT(DISTINCT order_id) AS orders,
            COUNT(*) AS order_items
        FROM dashboard_order_items
        GROUP BY order_month
        ORDER BY order_month;
        """,
        "monthly_revenue.csv",
    )

    # 3. Product category revenue
    export_query(
        conn,
        """
        SELECT
            product_category,
            ROUND(SUM(item_revenue), 2) AS revenue,
            COUNT(DISTINCT order_id) AS orders,
            COUNT(*) AS order_items,
            ROUND(AVG(review_score), 2) AS avg_review_score
        FROM dashboard_order_items
        GROUP BY product_category
        ORDER BY revenue DESC;
        """,
        "category_revenue.csv",
    )

    # 4. State revenue
    export_query(
        conn,
        """
        WITH state_order_totals AS (
            SELECT
                customer_state,
                order_id,
                SUM(item_revenue) AS order_revenue
            FROM dashboard_order_items
            GROUP BY customer_state, order_id
        )
        SELECT
            customer_state,
            ROUND(SUM(order_revenue), 2) AS revenue,
            COUNT(order_id) AS orders,
            ROUND(AVG(order_revenue), 2) AS average_order_value
        FROM state_order_totals
        GROUP BY customer_state
        ORDER BY revenue DESC;
        """,
        "state_revenue.csv",
    )

    # 5. Delivery time vs review score
    export_query(
        conn,
        """
        WITH order_delivery_reviews AS (
            SELECT
                order_id,
                MAX(delivery_days) AS delivery_days,
                MAX(review_score) AS review_score
            FROM dashboard_order_items
            WHERE delivery_days IS NOT NULL
              AND review_score IS NOT NULL
            GROUP BY order_id
        )
        SELECT
            CASE
                WHEN delivery_days <= 5 THEN '0-5 days'
                WHEN delivery_days <= 10 THEN '6-10 days'
                WHEN delivery_days <= 20 THEN '11-20 days'
                ELSE '20+ days'
            END AS delivery_time_group,
            COUNT(*) AS orders,
            ROUND(AVG(review_score), 2) AS avg_review_score
        FROM order_delivery_reviews
        GROUP BY delivery_time_group
        ORDER BY
            CASE delivery_time_group
                WHEN '0-5 days' THEN 1
                WHEN '6-10 days' THEN 2
                WHEN '11-20 days' THEN 3
                ELSE 4
            END;
        """,
        "delivery_review.csv",
    )

    # 6. Payment type summary
    export_query(
        conn,
        """
        SELECT
            payment_types,
            COUNT(DISTINCT order_id) AS orders,
            ROUND(SUM(item_revenue), 2) AS revenue
        FROM dashboard_order_items
        GROUP BY payment_types
        ORDER BY orders DESC;
        """,
        "payment_summary.csv",
    )

    # 7. Top sellers
    export_query(
        conn,
        """
        SELECT
            seller_id,
            seller_city,
            seller_state,
            ROUND(SUM(item_revenue), 2) AS revenue,
            COUNT(DISTINCT order_id) AS orders,
            COUNT(*) AS order_items,
            ROUND(AVG(review_score), 2) AS avg_review_score
        FROM dashboard_order_items
        WHERE review_score IS NOT NULL
        GROUP BY seller_id, seller_city, seller_state
        ORDER BY revenue DESC
        LIMIT 50;
        """,
        "top_sellers.csv",
    )

    conn.close()
    print("All dashboard datasets exported successfully.")


if __name__ == "__main__":
    main()