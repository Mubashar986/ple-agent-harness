SELECT
  COALESCE(l.country_id, r.country_id) AS country_id,
  COALESCE(l.year, r.year) AS year,
  c.region,
  l.value AS left_value,
  r.value AS right_value,
  CASE
    WHEN l.country_id IS NOT NULL AND r.country_id IS NOT NULL THEN 'both'
    WHEN l.country_id IS NOT NULL THEN 'left_only'
    ELSE 'right_only'
  END AS status
FROM left_measurements AS l
FULL OUTER JOIN right_measurements AS r
  ON l.country_id = r.country_id AND l.year = r.year
LEFT JOIN countries AS c
  ON c.country_id = COALESCE(l.country_id, r.country_id)
ORDER BY country_id, year;
