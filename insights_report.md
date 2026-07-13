# E-Commerce Customer & Sales Analytics Dashboard – Insights Report

## Project Objective

The goal of this project was to analyze e-commerce sales, customer behavior, delivery performance, and customer satisfaction using SQL, Python, and dashboard reporting.

## Dataset Scope

- Dataset: Olist Brazilian E-Commerce Dataset
- Analysis level: delivered orders, order-item level for revenue analysis
- Date range: 2016-09-15 to 2018-08-29
- Total revenue: R$15,489,665.55
- Total delivered orders: 96,478
- Total order items: 110,840
- Average order value: R$160.55
- Average review score: 4.16
- Average delivery time: 12.56 days
- On-time delivery rate: 91.88%

## Business Questions

### 1. Which product categories generate the most revenue?

The highest-revenue category is **health_beauty**, generating **R$1,417,268.99** from **8,647 orders**.

Top revenue categories include:

1. health_beauty – R$1,417,268.99
2. watches_gifts – R$1,265,552.91
3. bed_bath_table – R$1,241,489.78
4. sports_leisure – R$1,124,637.43
5. computers_accessories – R$1,041,314.27

### 2. Which customer regions generate the most orders and revenue?

The strongest customer region is **SP**, with **R$5,799,283.95** revenue and **40,501 orders**.

The top five states by revenue are:

1. SP – R$5,799,283.95
2. RJ – R$2,063,593.64
3. MG – R$1,826,486.53
4. RS – R$865,877.26
5. PR – R$785,095.06

### 3. How does revenue change over time?

Revenue peaks in **2017-11**, with **R$1,161,920.53** revenue and **7,289 orders**. Revenue grows strongly after the early months of the dataset and remains high through 2017–2018, with visible seasonality and monthly variation.

### 4. How does delivery time affect customer review scores?

Delivery time has a clear relationship with customer satisfaction. Orders delivered within **0-5 days** have the highest average review score at **4.45**, while orders delivered in **20+ days** have the lowest average review score at **3.23**.

This suggests that longer delivery times are associated with weaker customer satisfaction.

### 5. Which categories have strong sales but weaker satisfaction?

Several high-revenue categories have average review scores below 4.0. Important examples include:

- **bed_bath_table**: R$1,241,489.78 revenue, 9,272 orders, average review score 3.92
- **computers_accessories**: R$1,041,314.27 revenue, 6,530 orders, average review score 3.98
- **furniture_decor**: R$888,357.07 revenue, 6,307 orders, average review score 3.95
- **office_furniture**: R$336,761.47 revenue, 1,254 orders, average review score 3.52
- **unknown**: R$198,581.96 revenue, 1,392 orders, average review score 3.94
- **home_construction**: R$95,154.08 revenue, 483 orders, average review score 3.96

These categories should be reviewed because they combine strong commercial importance with weaker customer satisfaction.

### 6. What recommendations can improve sales and customer experience?

The business should focus on improving delivery reliability, monitoring low-review high-revenue categories, and strengthening high-performing regions and sellers. Since **credit_card** is the dominant payment type with **72,122 orders**, payment behavior should also be considered in customer experience and checkout optimization.

## Key Insights

1. Total revenue from delivered orders is **R$15,489,665.55**, across **96,478 orders** and **110,840 order items**.
2. The strongest product category is **health_beauty**, generating **R$1,417,268.99**.
3. The strongest customer state is **SP**, generating **R$5,799,283.95** and **40,501 orders**.
4. Revenue peaks in **2017-11**, suggesting strong monthly variation and possible seasonality.
5. Delivery time is strongly linked to satisfaction: **0-5 days** deliveries average **4.45**, while **20+ days** deliveries average only **3.23**.
6. **credit_card** is the dominant payment type, representing **72,122 orders** and **R$12,008,829.96** revenue.
7. Some high-revenue categories, including **bed_bath_table**, **computers_accessories**, and **furniture_decor**, have average review scores below 4.0.

## Recommendations

1. **Improve delivery reliability.** Long delivery times are associated with lower review scores, so reducing delays should improve customer satisfaction.
2. **Prioritize high-revenue, low-review categories.** Categories such as bed_bath_table, computers_accessories, and furniture_decor should be investigated for delivery, product quality, or seller-performance issues.
3. **Strengthen regional growth strategy.** Since SP dominates revenue, the business should protect this core market while identifying growth opportunities in other high-value states such as RJ and MG.
4. **Monitor top sellers.** The top sellers generate significant revenue, but seller review scores vary. Seller-level monitoring can help identify operational risks.
5. **Optimize payment and checkout experience.** Credit card payments dominate orders and revenue, so checkout reliability and payment UX should remain a priority.

## Tools Used

SQL, Python, CSV processing, Excel dashboarding, GitHub.

## Dashboard Contents

The Excel workbook includes:

- KPI cards for revenue, orders, average order value, review score, and delivery time
- Monthly revenue trend chart
- Top 10 product categories by revenue chart
- Revenue by customer state chart
- Orders by payment type chart
- Average review score by product category chart
- Delivery time vs review score chart
- Top sellers by revenue chart
- Filter-ready data table with Year, Month, Product Category, Customer State, and Payment Type fields
