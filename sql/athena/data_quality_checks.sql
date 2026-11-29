-- Detect duplicate event identifiers.
SELECT
    event_id,
    COUNT(*) AS occurrences
FROM retail_analytics.retail_curated
GROUP BY event_id
HAVING COUNT(*) > 1;


-- Detect records with invalid financial calculations.
SELECT *
FROM retail_analytics.retail_curated
WHERE net_amount < 0
   OR discount_amount > gross_amount;


-- Revenue by region, including unknown-region records.
SELECT
    region,
    COUNT(*) AS event_count,
    SUM(net_amount) AS net_revenue
FROM retail_analytics.retail_curated
GROUP BY region
ORDER BY net_revenue DESC;
