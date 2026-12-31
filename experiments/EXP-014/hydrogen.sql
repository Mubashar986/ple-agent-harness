WITH ranked_intervals AS (
SELECT
substr(day, 1, 7) AS month,
day,
usage_centi_kwh,
load_type,
ROW_NUMBER() OVER (
PARTITION BY substr(day, 1, 7)
ORDER BY usage_centi_kwh ASC, day ASC, time ASC
) AS rn,
COUNT() OVER (
PARTITION BY substr(day, 1, 7)
) AS total_intervals
FROM readings
),
monthly_agg AS (
SELECT
month,
COUNT() AS intervals,
COUNT(DISTINCT day) AS days,
SUM(usage_centi_kwh) / 100.0 AS total_kwh,
MAX(usage_centi_kwh) / 25.0 AS peak_kw,
MAX(CASE WHEN rn = (19 * total_intervals + 19) / 20 THEN usage_centi_kwh END) / 25.0 AS p95_kw,
SUM(CASE WHEN load_type = 'Maximum_Load' THEN usage_centi_kwh ELSE 0 END) / 100.0 AS maximum_load_kwh
FROM ranked_intervals
GROUP BY month
),
daily_totals AS (
SELECT
substr(day, 1, 7) AS month,
day,
SUM(usage_centi_kwh) AS day_centi_kwh
FROM readings
GROUP BY substr(day, 1, 7), day
),
ranked_days AS (
SELECT
month,
day,
day_centi_kwh,
ROW_NUMBER() OVER (
PARTITION BY month
ORDER BY day_centi_kwh DESC, day ASC
) AS day_rn
FROM daily_totals
)
SELECT
m.month,
m.intervals,
m.days,
m.total_kwh,
m.peak_kw,
m.p95_kw,
m.maximum_load_kwh,
d.day AS largest_day,
d.day_centi_kwh / 100.0 AS largest_day_kwh
FROM monthly_agg m
JOIN ranked_days d
ON d.month = m.month
AND d.day_rn = 1
ORDER BY m.month ASC;
