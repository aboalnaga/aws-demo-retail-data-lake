SELECT
    product_id,
    product_name,
    category,
    SUM(quantity) AS units_sold,
    SUM(net_amount) AS net_revenue,
    COUNT(DISTINCT order_id) AS order_count
FROM retail_analytics.retail_curated
WHERE event_date BETWEEN DATE '2026-11-01'
                     AND DATE '2026-11-30'
GROUP BY
    product_id,
    product_name,
    category
ORDER BY net_revenue DESC
LIMIT 20;
