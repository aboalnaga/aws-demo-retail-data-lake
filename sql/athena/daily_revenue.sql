SELECT
    event_date,
    region,
    COUNT(DISTINCT order_id) AS order_count,
    SUM(quantity) AS units_sold,
    SUM(gross_amount) AS gross_revenue,
    SUM(discount_amount) AS total_discount,
    SUM(net_amount) AS net_revenue,
    AVG(net_amount) AS average_line_value
FROM retail_analytics.retail_curated
WHERE event_date >= DATE '2026-11-01'
  AND event_date < DATE '2026-12-01'
GROUP BY
    event_date,
    region
ORDER BY
    event_date,
    net_revenue DESC;
