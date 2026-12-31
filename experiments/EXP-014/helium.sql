WITH base AS (
SELECT
SUBSTR(day, 1, 7) AS month,
day,
time,
usage_centi_kwh,
load_type
FROM readings
),
monthly_agg AS (
SELECT
month,
COUNT(*) AS intervals,
COUNT(DISTINCT day) AS days,
SUM(usage_centi_kwh) AS total_centi_kwh,
MAX(usage_centi_kwh) AS peak_centi_kwh,
SUM(CASE WHEN load_type = 'Maximum_Load' THEN usage_centi_kwh ELSE 0 END) AS maximum_load_centi_kwh
FROM base
GROUP BY month
),
ranked_intervals AS (
SELECT
month,
usage_centi_kwh,
ROW_NUMBER() OVER (
PARTITION BY month
ORDER BY usage_centi_kwh ASC, day ASC, time ASC, load_type ASC
) AS rn
FROM base
),
daily_totals AS (
SELECT
month,
day,
SUM(usage_centi_kwh) AS day_centi_kwh
FROM base
GROUP BY month, day
),
ranked_days AS (
SELECT
month,
day,
day_centi_kwh,
ROW_NUMBER() OVER (
PARTITION BY month
ORDER BY day_centi_kwh DESC, day ASC
) AS rn
FROM daily_totals
)
SELECT
m.month AS month,
m.intervals AS intervals,
m.days AS days,
m.total_centi_kwh / 100.0 AS total_kwh,
m.peak_centi_kwh / 25.0 AS peak_kw,
ri.usage_centi_kwh / 25.0 AS p95_kw,
m.maximum_load_centi_kwh / 100.0 AS maximum_load_kwh,
rd.day AS largest_day,
rd.day_centi_kwh / 100.0 AS largest_day_kwh
FROM monthly_agg AS m
INNER JOIN ranked_intervals AS ri
ON ri.month = m.month
AND ri.rn = (19 * m.intervals + 19) / 20
INNER JOIN ranked_days AS rd
ON rd.month = m.month
AND rd.rn = 1
ORDER BY m.month ASC;
