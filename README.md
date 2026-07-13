# E-Commerce Customer & Sales Analytics Dashboard

An end-to-end data analytics and business intelligence project using the **Olist Brazilian E-Commerce Dataset**.

This project analyzes sales performance, customer regions, product categories, payments, delivery performance, seller performance, and customer satisfaction using **SQL, Python, Pandas, Matplotlib, and Excel**.

## Dashboard Preview

![Dashboard Preview](dashboard/screenshots/ecommerce_dashboard_full_preview.png)

## Project Objective

The goal of this project was to build a complete analytics workflow from raw e-commerce data to business insights.

The project includes:

- Loading raw CSV files into a SQLite database
- Running SQL data quality checks
- Creating a reusable SQL dashboard view
- Writing KPI and business analysis queries
- Performing exploratory data analysis in Python
- Exporting dashboard-ready CSV files
- Building an Excel dashboard
- Writing business insights and recommendations

## Dataset

**Dataset:** Olist Brazilian E-Commerce Public Dataset  
**Source:** Kaggle  
**Period analyzed:** 2016–2018  
**Scope:** Delivered orders only  
**Granularity:** Order-item level  

The dataset includes multiple relational tables:

| Table | Description |
|---|---|
| `orders` | Order status and timestamps |
| `order_items` | Product-level order items, price, freight value, and seller ID |
| `customers` | Customer city, state, and customer identifiers |
| `products` | Product category and product attributes |
| `sellers` | Seller location and seller identifiers |
| `order_payments` | Payment type, payment value, and installment data |
| `order_reviews` | Customer review scores |
| `category_translation` | English translations of product category names |
| `geolocation` | Brazilian zip code geolocation data |

## Tools Used

- SQL / SQLite
- Python
- Pandas
- Matplotlib
- Excel
- Jupyter Notebook
- Git / GitHub

## Project Workflow

```text
Raw CSV files
→ SQLite database
→ SQL data checks
→ SQL dashboard view
→ KPI and business analysis queries
→ Python EDA
→ Dashboard-ready CSV exports
→ Excel dashboard
→ Insights report
```

## Repository Structure

```text
project222/
├── dashboard/
│   ├── ecommerce_customer_sales_dashboard_full.xlsx
│   └── screenshots/
│       └── ecommerce_dashboard_full_preview.png
│
├── data/
│   ├── raw/
│   └── processed/
│       ├── olist_dashboard_data.csv
│       ├── monthly_revenue.csv
│       ├── category_revenue.csv
│       ├── state_revenue.csv
│       ├── delivery_review.csv
│       ├── payment_summary.csv
│       └── top_sellers.csv
│
├── database/
│   └── olist.db
│
├── notebooks/
│   └── 01_eda.ipynb
│
├── reports/
│   └── insights_report.md
│
├── sql/
│   ├── 01_create_database.py
│   ├── 02_basic_checks.sql
│   ├── 03_run_basic_checks.py
│   ├── 04_create_dashboard_view.sql
│   ├── 05_run_dashboard_view.py
│   ├── 06_kpi_queries.sql
│   ├── 07_business_questions.sql
│   └── 08_export_dashboard_data.py
│
├── README.md
└── requirements.txt
```

## Business Questions

This project answers the following business questions:

1. Which product categories generate the most revenue?
2. Which customer states generate the most orders and revenue?
3. How does revenue change over time?
4. How does delivery time affect customer review scores?
5. Which categories have high revenue but lower satisfaction?
6. Which payment methods are most used?
7. Which sellers generate the most revenue?

## Key KPIs

| KPI | Value |
|---|---:|
| Total Revenue | R$15,489,665.55 |
| Delivered Orders | 96,478 |
| Order Items | 110,840 |
| Average Order Value | R$160.55 |
| Average Review Score | 4.16 |
| Average Delivery Time | 12.56 days |
| On-Time Delivery Rate | 91.88% |

## Dashboard Features

The Excel dashboard includes:

- KPI cards
- Monthly revenue trend
- Top product categories by revenue
- Revenue by customer state
- Orders by payment type
- Average review score by product category
- Delivery time vs review score
- Top sellers by revenue
- Filter-ready data for year, month, product category, customer state, and payment type

## Key Insights

- **Health and beauty** was the highest-revenue category, generating over **R$1.4M**.
- **São Paulo (SP)** was the strongest customer state, generating over **R$5.7M** in revenue.
- Revenue peaked in **November 2017**, suggesting strong seasonal demand.
- Faster deliveries were associated with higher review scores.
- Orders delivered in **0–5 days** had an average review score of **4.45**.
- Orders delivered in **20+ days** had an average review score of **3.23**.
- Some high-revenue categories, such as **bed_bath_table** and **computers_accessories**, had average review scores below 4.0.
- Credit card was the dominant payment method, representing the majority of orders and revenue.

## Recommendations

- Improve delivery speed and reliability to increase customer satisfaction.
- Investigate high-revenue categories with lower review scores.
- Maintain strong performance in São Paulo while identifying growth opportunities in other states.
- Monitor top sellers to identify operational and customer satisfaction risks.
- Continue optimizing the checkout and credit card payment experience.

## How to Run the Project

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/ecommerce-customer-sales-dashboard.git
cd ecommerce-customer-sales-dashboard
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Add the dataset

Download the Olist Brazilian E-Commerce Dataset from Kaggle and place the raw CSV files inside:

```text
data/raw/
```

Expected files:

```text
olist_customers_dataset.csv
olist_geolocation_dataset.csv
olist_order_items_dataset.csv
olist_order_payments_dataset.csv
olist_order_reviews_dataset.csv
olist_orders_dataset.csv
olist_products_dataset.csv
olist_sellers_dataset.csv
product_category_name_translation.csv
```

### 5. Create the SQLite database

```bash
python sql/01_create_database.py
```

### 6. Run basic checks

```bash
python sql/03_run_basic_checks.py
```

### 7. Create the dashboard SQL view

```bash
python sql/05_run_dashboard_view.py
```

### 8. Export dashboard-ready CSV files

```bash
python sql/08_export_dashboard_data.py
```

### 9. Open the dashboard

Open:

```text
dashboard/ecommerce_customer_sales_dashboard_full.xlsx
```

## Notes

Revenue was calculated as:

```text
item_revenue = price + freight_value
```

Only delivered orders were used in the main analysis:

```text
order_status = 'delivered'
```

## Project Outcome

This project demonstrates practical skills in:

- SQL database creation
- SQL joins and KPI queries
- Data cleaning
- Exploratory data analysis
- Business intelligence dashboarding
- Business insight generation
- Reporting and recommendations

The project is designed for roles such as:

- Data Analyst
- BI Analyst
- Analytics Intern
- Data Science Intern
- Junior Data Consultant