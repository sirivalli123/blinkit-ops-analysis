USE blinkit_ops;

-- A3: row counts and checksum
SELECT COUNT(*) AS clusters_count FROM clusters;
SELECT COUNT(*) AS dark_stores_count FROM dark_stores;
SELECT COUNT(*) AS categories_count FROM categories;
SELECT COUNT(*) AS orders_count FROM orders;
SELECT SUM(delivery_minutes) AS sum_delivery_minutes,
       SUM(order_value_inr) AS sum_order_value_inr
FROM orders;

-- A4a: orders whose store does not exist
SELECT COUNT(*) AS orders_without_store
FROM orders o
LEFT JOIN dark_stores ds ON o.store_id = ds.store_id
WHERE ds.store_id IS NULL;

-- A4b: order count per store; COUNT(column) ignores NULL from unmatched row
SELECT ds.store_id, ds.store_name, COUNT(o.order_id) AS order_count
FROM dark_stores ds
LEFT JOIN orders o ON ds.store_id = o.store_id
GROUP BY ds.store_id, ds.store_name
ORDER BY order_count ASC, ds.store_id;

-- A4c: contrast COUNT(*)
SELECT ds.store_id, ds.store_name, COUNT(*) AS joined_row_count
FROM dark_stores ds
LEFT JOIN orders o ON ds.store_id = o.store_id
GROUP BY ds.store_id, ds.store_name
ORDER BY joined_row_count ASC, ds.store_id;

-- A5: run each statement in this exact order; inspect the three COUNT results
START TRANSACTION;
SELECT COUNT(*) AS store16_week8_before
FROM orders WHERE store_id = 16 AND order_week = 8;
DELETE FROM orders WHERE store_id = 16 AND order_week = 8;
SELECT COUNT(*) AS total_after_delete FROM orders;
ROLLBACK;
SELECT COUNT(*) AS total_after_rollback FROM orders;

-- C1: by city
SELECT c.city, COUNT(*) AS orders,
       ROUND(100.0 * SUM(o.within_10_min) / COUNT(*), 1) AS compliance_pct,
       ROUND(AVG(o.delivery_minutes), 2) AS avg_delivery_minutes
FROM orders o
JOIN dark_stores ds ON o.store_id = ds.store_id
JOIN clusters c ON ds.cluster_id = c.cluster_id
GROUP BY c.city ORDER BY c.city;

-- C2: by hour
SELECT o.order_hour, COUNT(*) AS orders,
       ROUND(100.0 * SUM(o.within_10_min) / COUNT(*), 1) AS compliance_pct,
       ROUND(AVG(o.delivery_minutes), 2) AS avg_delivery_minutes
FROM orders o
GROUP BY o.order_hour ORDER BY o.order_hour;

-- C3: by cluster
SELECT cl.cluster_name, cl.city, COUNT(*) AS orders,
       ROUND(100.0 * SUM(o.within_10_min) / COUNT(*), 1) AS compliance_pct,
       ROUND(AVG(o.delivery_minutes), 2) AS avg_delivery_minutes
FROM orders o
JOIN dark_stores ds ON o.store_id = ds.store_id
JOIN clusters cl ON ds.cluster_id = cl.cluster_id
GROUP BY cl.cluster_id, cl.cluster_name, cl.city
ORDER BY compliance_pct ASC, cl.cluster_name;

-- C4: by category
SELECT cat.category_name, COUNT(*) AS orders,
       ROUND(100.0 * SUM(o.within_10_min) / COUNT(*), 1) AS compliance_pct,
       ROUND(AVG(o.delivery_minutes), 2) AS avg_delivery_minutes
FROM orders o
JOIN categories cat ON o.category_id = cat.category_id
GROUP BY cat.category_id, cat.category_name
ORDER BY compliance_pct ASC, cat.category_name;

-- C5: three lowest-compliance qualifying (>=100 orders) cluster/day-part cells
WITH cell_stats AS (
    SELECT cl.cluster_name, o.day_part, COUNT(*) AS orders,
           ROUND(100.0 * SUM(o.within_10_min) / COUNT(*), 1) AS compliance_pct
    FROM orders o
    JOIN dark_stores ds ON o.store_id = ds.store_id
    JOIN clusters cl ON ds.cluster_id = cl.cluster_id
    GROUP BY cl.cluster_id, cl.cluster_name, o.day_part
    HAVING COUNT(*) >= 100
),
ranked_cells AS (
    SELECT cluster_name, day_part, orders, compliance_pct,
           RANK() OVER (ORDER BY compliance_pct ASC) AS rnk
    FROM cell_stats
)
SELECT cluster_name, day_part, orders, compliance_pct, rnk
FROM ranked_cells WHERE rnk <= 3
ORDER BY rnk, cluster_name, day_part;

-- C6: worst cluster in each city
WITH cluster_stats AS (
    SELECT cl.city, cl.cluster_name, COUNT(*) AS orders,
           ROUND(100.0 * SUM(o.within_10_min) / COUNT(*), 1) AS compliance_pct
    FROM orders o
    JOIN dark_stores ds ON o.store_id = ds.store_id
    JOIN clusters cl ON ds.cluster_id = cl.cluster_id
    GROUP BY cl.city, cl.cluster_id, cl.cluster_name
),
ranked_clusters AS (
    SELECT cluster_stats.*,
           RANK() OVER (PARTITION BY city ORDER BY compliance_pct ASC) AS rnk
    FROM cluster_stats
)
SELECT city, cluster_name, orders, compliance_pct
FROM ranked_clusters WHERE rnk = 1
ORDER BY city;

-- C7: stores >20 percentage points below overall compliance
WITH store_stats AS (
    SELECT ds.store_id, ds.store_name, COUNT(*) AS orders,
           100.0 * SUM(o.within_10_min) / COUNT(*) AS compliance_pct
    FROM orders o
    JOIN dark_stores ds ON o.store_id = ds.store_id
    GROUP BY ds.store_id, ds.store_name
)
SELECT store_id, store_name, orders, ROUND(compliance_pct, 1) AS compliance_pct
FROM store_stats
WHERE compliance_pct < (
    SELECT 100.0 * SUM(within_10_min) / COUNT(*) - 20
    FROM orders
)
ORDER BY compliance_pct ASC;

-- C8: weekly trend by city
SELECT cl.city, o.order_week, COUNT(*) AS orders,
       ROUND(100.0 * SUM(o.within_10_min) / COUNT(*), 1) AS compliance_pct
FROM orders o
JOIN dark_stores ds ON o.store_id = ds.store_id
JOIN clusters cl ON ds.cluster_id = cl.cluster_id
GROUP BY cl.city, o.order_week
ORDER BY cl.city, o.order_week;

-- C9: top three cells by late-order count and late-order value
SELECT cl.cluster_name, o.day_part,
       COUNT(*) AS late_orders,
       SUM(o.order_value_inr) AS late_order_value_inr
FROM orders o
JOIN dark_stores ds ON o.store_id = ds.store_id
JOIN clusters cl ON ds.cluster_id = cl.cluster_id
WHERE o.delivery_minutes > 10
GROUP BY cl.cluster_id, cl.cluster_name, o.day_part
ORDER BY late_orders DESC, cl.cluster_name, o.day_part
LIMIT 3;

-- C9b: total late orders
SELECT COUNT(*) AS total_late_orders
FROM orders WHERE delivery_minutes > 10;

-- C10a: distinct counts for selectivity
SELECT COUNT(*) AS total_rows,
       COUNT(DISTINCT order_id) AS distinct_order_id,
       COUNT(DISTINCT store_id) AS distinct_store_id,
       COUNT(DISTINCT category_id) AS distinct_category_id,
       COUNT(DISTINCT order_hour) AS distinct_order_hour,
       COUNT(DISTINCT day_part) AS distinct_day_part
FROM orders;

-- C10b: composite index
CREATE INDEX idx_orders_store_hour ON orders (store_id, order_hour);
SHOW INDEX FROM orders;

-- C10c: leftmost-prefix interpretation (run the three filters separately)
SELECT * FROM orders WHERE store_id = 5;
SELECT * FROM orders WHERE store_id = 5 AND order_hour = 19;
SELECT * FROM orders WHERE order_hour = 19;

-- D1-H2: Fresh Produce vs all other categories, excluding Koramangala-HSR Afternoon
SELECT
    CASE WHEN cat.category_name = 'Fresh Produce'
         THEN 'Fresh Produce' ELSE 'All other categories' END AS category_group,
    COUNT(*) AS orders,
    ROUND(100.0 * SUM(o.within_10_min) / COUNT(*), 1) AS compliance_pct
FROM orders o
JOIN dark_stores ds ON o.store_id = ds.store_id
JOIN clusters cl ON ds.cluster_id = cl.cluster_id
JOIN categories cat ON o.category_id = cat.category_id
WHERE NOT (cl.cluster_name = 'Koramangala-HSR' AND o.day_part = 'Afternoon')
GROUP BY category_group
ORDER BY category_group;
