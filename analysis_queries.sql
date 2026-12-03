-- name: kpis
SELECT COUNT(*) AS total_shipments,
       ROUND(100.0 * SUM(status = 'Delivered') / SUM(status <> 'Cancelled'), 1) AS on_time_pct,
       ROUND(100.0 * SUM(status = 'Cancelled') / COUNT(*), 1) AS cancel_pct,
       ROUND(AVG(CASE WHEN status = 'Delayed' THEN actual_hours - planned_hours END), 1) AS avg_delay_hrs,
       ROUND(SUM(cost_rand) / 1e6, 2) AS total_cost_rm
FROM shipments;

-- name: monthly
SELECT SUBSTR(ship_date, 1, 7) AS month,
       COUNT(*) AS shipments,
       ROUND(100.0 * SUM(status = 'Delivered') / SUM(status <> 'Cancelled'), 1) AS on_time_pct
FROM shipments GROUP BY month ORDER BY month;

-- name: by_carrier
SELECT c.carrier_name, COUNT(*) AS shipments,
       ROUND(100.0 * SUM(s.status = 'Delivered') / SUM(s.status <> 'Cancelled'), 1) AS on_time_pct,
       ROUND(AVG(CASE WHEN s.status = 'Delayed' THEN s.actual_hours - s.planned_hours END), 1) AS avg_delay_hrs
FROM shipments s JOIN carriers c USING (carrier_id)
GROUP BY c.carrier_name ORDER BY on_time_pct;

-- name: by_weekday
SELECT CASE STRFTIME('%w', ship_date) WHEN '0' THEN 'Sun' WHEN '1' THEN 'Mon' WHEN '2' THEN 'Tue' WHEN '3' THEN 'Wed'
            WHEN '4' THEN 'Thu' WHEN '5' THEN 'Fri' ELSE 'Sat' END AS weekday,
       STRFTIME('%w', ship_date) AS dow,
       ROUND(100.0 * SUM(status = 'Delivered') / SUM(status <> 'Cancelled'), 1) AS on_time_pct
FROM shipments GROUP BY dow ORDER BY dow;

-- name: delay_reasons
SELECT delay_reason, COUNT(*) AS delays
FROM shipments WHERE status = 'Delayed' GROUP BY delay_reason ORDER BY delays DESC;

-- name: by_route
SELECT r.origin || ' - ' || r.destination AS route, r.distance_km, COUNT(*) AS shipments,
       ROUND(100.0 * SUM(s.status = 'Delivered') / SUM(s.status <> 'Cancelled'), 1) AS on_time_pct,
       ROUND(SUM(s.cost_rand) / SUM(s.distance_km_tmp), 2) AS cost_per_km
FROM (SELECT sh.*, r2.distance_km AS distance_km_tmp FROM shipments sh JOIN routes r2 USING (route_id)
      WHERE sh.status <> 'Cancelled') s
JOIN routes r USING (route_id)
GROUP BY route, r.distance_km ORDER BY on_time_pct;

-- name: month_end_effect
SELECT CASE WHEN CAST(STRFTIME('%d', ship_date) AS INT) >= 28 THEN 'Month-end (28th+)' ELSE 'Rest of month' END AS period,
       COUNT(*) AS shipments,
       ROUND(100.0 * SUM(status = 'Delivered') / SUM(status <> 'Cancelled'), 1) AS on_time_pct
FROM shipments GROUP BY period;

-- name: carrier_breakdowns
SELECT c.carrier_name,
       ROUND(100.0 * SUM(s.delay_reason = 'Vehicle breakdown') / SUM(s.status = 'Delayed'), 1) AS breakdown_share_of_delays_pct
FROM shipments s JOIN carriers c USING (carrier_id)
GROUP BY c.carrier_name ORDER BY breakdown_share_of_delays_pct DESC;

-- name: running_on_time_window
-- window function: 3-month rolling on-time %
WITH m AS (
  SELECT SUBSTR(ship_date, 1, 7) AS month, SUM(status = 'Delivered') AS ok, SUM(status <> 'Cancelled') AS total
  FROM shipments GROUP BY month)
SELECT month,
       ROUND(100.0 * SUM(ok) OVER (ORDER BY month ROWS 2 PRECEDING) / SUM(total) OVER (ORDER BY month ROWS 2 PRECEDING), 1) AS rolling_3m_on_time_pct
FROM m ORDER BY month;
