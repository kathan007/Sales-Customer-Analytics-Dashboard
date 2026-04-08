-- =============================================================
-- sales_analytics_queries.sql
-- Sales & Customer Analytics — Core SQL Queries
-- DB: SQLite (sales_analytics.db) | Compatible with PostgreSQL/MySQL
-- =============================================================


-- =============================================================
-- 1. REVENUE & PROFIT OVERVIEW
-- =============================================================

-- Overall KPIs
SELECT
    COUNT(DISTINCT order_id)        AS total_orders,
    COUNT(DISTINCT customer_id)     AS total_customers,
    ROUND(SUM(revenue), 2)          AS total_revenue,
    ROUND(SUM(profit), 2)           AS total_profit,
    ROUND(AVG(revenue), 2)          AS avg_order_value,
    ROUND(SUM(profit) / SUM(revenue) * 100, 2) AS overall_margin_pct
FROM fact_orders
WHERE status = 'Delivered';


-- =============================================================
-- 2. REVENUE BY YEAR & QUARTER (Trend)
-- =============================================================

SELECT
    year,
    quarter,
    COUNT(DISTINCT order_id)    AS orders,
    ROUND(SUM(revenue), 2)      AS revenue,
    ROUND(SUM(profit), 2)       AS profit,
    ROUND(SUM(profit) / SUM(revenue) * 100, 2) AS margin_pct
FROM fact_orders
WHERE status = 'Delivered'
GROUP BY year, quarter
ORDER BY year, quarter;


-- =============================================================
-- 3. MONTHLY REVENUE TREND WITH MoM GROWTH
-- =============================================================

SELECT
    year,
    month,
    month_name,
    total_revenue,
    total_profit,
    total_orders,
    unique_customers,
    avg_order_value,
    profit_margin_pct,
    COALESCE(mom_growth_pct, 0) AS mom_growth_pct
FROM monthly_kpi
ORDER BY year, month;


-- =============================================================
-- 4. REVENUE BY PRODUCT CATEGORY
-- =============================================================

SELECT
    p.category,
    COUNT(DISTINCT o.order_id)      AS total_orders,
    SUM(o.quantity)                 AS units_sold,
    ROUND(SUM(o.revenue), 2)        AS total_revenue,
    ROUND(SUM(o.profit), 2)         AS total_profit,
    ROUND(AVG(o.profit_margin_pct), 2) AS avg_margin_pct,
    ROUND(SUM(o.revenue) * 100.0 /
          (SELECT SUM(revenue) FROM fact_orders WHERE status='Delivered'), 2)
                                    AS revenue_share_pct
FROM fact_orders o
JOIN dim_products p ON o.product_id = p.product_id
WHERE o.status = 'Delivered'
GROUP BY p.category
ORDER BY total_revenue DESC;


-- =============================================================
-- 5. TOP 10 BEST-SELLING PRODUCTS
-- =============================================================

SELECT
    p.product_name,
    p.category,
    SUM(o.quantity)             AS units_sold,
    ROUND(SUM(o.revenue), 2)   AS total_revenue,
    ROUND(SUM(o.profit), 2)    AS total_profit,
    ROUND(AVG(p.margin_pct), 2) AS product_margin_pct
FROM fact_orders o
JOIN dim_products p ON o.product_id = p.product_id
WHERE o.status = 'Delivered'
GROUP BY p.product_name, p.category
ORDER BY total_revenue DESC
LIMIT 10;


-- =============================================================
-- 6. REVENUE BY REGION & SEGMENT
-- =============================================================

SELECT
    c.region,
    c.segment,
    COUNT(DISTINCT o.order_id)     AS orders,
    COUNT(DISTINCT o.customer_id)  AS customers,
    ROUND(SUM(o.revenue), 2)       AS revenue,
    ROUND(SUM(o.profit), 2)        AS profit,
    ROUND(AVG(o.revenue), 2)       AS avg_order_value
FROM fact_orders o
JOIN dim_customers c ON o.customer_id = c.customer_id
WHERE o.status = 'Delivered'
GROUP BY c.region, c.segment
ORDER BY revenue DESC;


-- =============================================================
-- 7. CUSTOMER LIFETIME VALUE (CLV)
-- =============================================================

SELECT
    o.customer_id,
    c.name,
    c.segment,
    c.region,
    COUNT(DISTINCT o.order_id)     AS total_orders,
    SUM(o.quantity)                AS total_units,
    ROUND(SUM(o.revenue), 2)       AS lifetime_revenue,
    ROUND(SUM(o.profit), 2)        AS lifetime_profit,
    ROUND(AVG(o.revenue), 2)       AS avg_order_value,
    MIN(o.order_date)              AS first_order,
    MAX(o.order_date)              AS last_order
FROM fact_orders o
JOIN dim_customers c ON o.customer_id = c.customer_id
WHERE o.status = 'Delivered'
GROUP BY o.customer_id, c.name, c.segment, c.region
ORDER BY lifetime_revenue DESC
LIMIT 20;


-- =============================================================
-- 8. RFM CUSTOMER SEGMENTATION SUMMARY
-- =============================================================

SELECT
    customer_segment,
    COUNT(*)                        AS customer_count,
    ROUND(AVG(recency_days), 0)     AS avg_recency_days,
    ROUND(AVG(frequency), 1)        AS avg_orders,
    ROUND(AVG(monetary), 2)         AS avg_lifetime_value,
    ROUND(SUM(monetary), 2)         AS total_revenue_contribution
FROM rfm_analysis
GROUP BY customer_segment
ORDER BY avg_lifetime_value DESC;


-- =============================================================
-- 9. CHURN RISK — Customers With No Orders in Last 180 Days
-- =============================================================

SELECT
    r.customer_id,
    c.name,
    c.segment,
    c.region,
    r.recency_days,
    r.frequency         AS total_orders,
    ROUND(r.monetary, 2) AS lifetime_value,
    r.customer_segment
FROM rfm_analysis r
JOIN dim_customers c ON r.customer_id = c.customer_id
WHERE r.recency_days > 180
  AND r.customer_segment NOT IN ('Lost')
ORDER BY r.monetary DESC
LIMIT 50;


-- =============================================================
-- 10. PAYMENT METHOD ANALYSIS
-- =============================================================

SELECT
    payment_method,
    COUNT(order_id)             AS total_orders,
    ROUND(SUM(revenue), 2)     AS total_revenue,
    ROUND(AVG(revenue), 2)     AS avg_order_value,
    ROUND(COUNT(order_id) * 100.0 /
          (SELECT COUNT(*) FROM fact_orders WHERE status='Delivered'), 2)
                                AS order_share_pct
FROM fact_orders
WHERE status = 'Delivered'
GROUP BY payment_method
ORDER BY total_revenue DESC;


-- =============================================================
-- 11. ORDER STATUS BREAKDOWN
-- =============================================================

SELECT
    status,
    COUNT(order_id)                                             AS order_count,
    ROUND(SUM(revenue), 2)                                     AS revenue,
    ROUND(COUNT(order_id) * 100.0 / SUM(COUNT(order_id)) OVER(), 2) AS pct_of_total
FROM fact_orders
GROUP BY status
ORDER BY order_count DESC;


-- =============================================================
-- 12. DISCOUNT IMPACT ON PROFIT MARGIN
-- =============================================================

SELECT
    CASE
        WHEN discount = 0           THEN 'No Discount'
        WHEN discount <= 0.05       THEN '1-5%'
        WHEN discount <= 0.10       THEN '6-10%'
        WHEN discount <= 0.15       THEN '11-15%'
        ELSE '16%+'
    END AS discount_band,
    COUNT(order_id)                         AS orders,
    ROUND(AVG(profit_margin_pct), 2)        AS avg_margin_pct,
    ROUND(SUM(revenue), 2)                  AS total_revenue,
    ROUND(SUM(profit), 2)                   AS total_profit
FROM fact_orders
WHERE status = 'Delivered'
GROUP BY discount_band
ORDER BY avg_margin_pct DESC;


-- =============================================================
-- 13. DAILY ORDERS (for time-series / forecasting prep)
-- =============================================================

SELECT
    order_date,
    year,
    month,
    day_of_week,
    COUNT(order_id)         AS daily_orders,
    ROUND(SUM(revenue), 2) AS daily_revenue,
    ROUND(SUM(profit), 2)  AS daily_profit
FROM fact_orders
WHERE status = 'Delivered'
GROUP BY order_date, year, month, day_of_week
ORDER BY order_date;


-- =============================================================
-- 14. REPEAT VS FIRST-TIME BUYERS
-- =============================================================

WITH order_counts AS (
    SELECT customer_id, COUNT(DISTINCT order_id) AS num_orders
    FROM fact_orders
    WHERE status = 'Delivered'
    GROUP BY customer_id
)
SELECT
    CASE WHEN num_orders = 1 THEN 'First-Time Buyer'
         ELSE 'Repeat Buyer' END AS buyer_type,
    COUNT(*)                    AS customer_count,
    ROUND(AVG(num_orders), 2)  AS avg_orders_per_customer
FROM order_counts
GROUP BY buyer_type;


-- =============================================================
-- 15. PRODUCT CATEGORY SEASONALITY (Revenue by Month × Category)
-- =============================================================

SELECT
    o.month,
    o.month_name,
    p.category,
    ROUND(SUM(o.revenue), 2) AS monthly_revenue
FROM fact_orders o
JOIN dim_products p ON o.product_id = p.product_id
WHERE o.status = 'Delivered'
GROUP BY o.month, o.month_name, p.category
ORDER BY o.month, monthly_revenue DESC;
