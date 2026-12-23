-- name: bom_explosion
-- Multi-level BOM explosion with a recursive CTE: every bought part each order needs, and the week it is needed.
-- A child is needed when its parent starts, i.e. the parent's need week minus the parent's assembly lead time.
WITH RECURSIVE x(order_id, item_id, qty, need_week) AS (
    SELECT o.order_id, b.child, b.qty, o.due_week - f.lead_time
    FROM orders o
    JOIN items f ON f.item_id = o.item_id
    JOIN bom b ON b.parent = o.item_id
    UNION ALL
    SELECT x.order_id, b.child, x.qty * b.qty, x.need_week - p.lead_time
    FROM x
    JOIN items p ON p.item_id = x.item_id
    JOIN bom b ON b.parent = x.item_id
)
SELECT x.item_id, x.need_week, SUM(x.qty) AS qty, COUNT(DISTINCT x.order_id) AS orders
FROM x
JOIN items i ON i.item_id = x.item_id
WHERE i.type = 'Buy'
GROUP BY x.item_id, x.need_week
ORDER BY x.item_id, x.need_week;

-- name: supplier_scorecard
-- Two years of purchase order history: on-time delivery, average lateness and rejected lots by supplier.
SELECT s.supplier_id,
       s.category,
       COUNT(*)                                           AS po_lines,
       ROUND(AVG(h.quoted_lt), 1)                         AS quoted_lt_weeks,
       ROUND(100.0 * AVG(h.actual_lt <= h.quoted_lt), 1)  AS on_time_pct,
       ROUND(AVG(h.actual_lt - h.quoted_lt), 2)           AS avg_weeks_late,
       ROUND(100.0 * AVG(h.rejected), 1)                  AS rejected_pct
FROM history h
JOIN suppliers s ON s.supplier_id = h.supplier_id
GROUP BY s.supplier_id, s.category
ORDER BY on_time_pct;

-- name: shortages
-- Weekly shortage tracker: open purchase order lines that will arrive after the week they are needed,
-- ranked by value of the customer orders waiting on them multiplied by weeks late.
SELECT p.po_id,
       p.item_id,
       i.name,
       i.supplier_id,
       p.qty,
       p.need_week,
       p.expected_week,
       p.expected_week - p.need_week                     AS weeks_late,
       p.orders_waiting,
       ROUND(p.value_at_risk_cr, 2)                      AS value_at_risk_cr,
       RANK() OVER (ORDER BY p.value_at_risk_cr * (p.expected_week - p.need_week) DESC) AS priority
FROM po p
JOIN items i ON i.item_id = p.item_id
CROSS JOIN review r
WHERE p.release_week <= r.week
  AND p.expected_week > r.week
  AND p.expected_week > p.need_week
ORDER BY priority;
