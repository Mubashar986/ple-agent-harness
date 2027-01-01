SELECT
    COALESCE(l.country_id, r.country_id) AS country_id,
    COALESCE(l.year, r.year) AS year,
    c.region AS region,
    l.value AS loss_pct,
    r.value AS renewable_pct,
    CASE
        WHEN l.country_id IS NOT NULL AND r.country_id IS NOT NULL THEN 'both'
        WHEN l.country_id IS NOT NULL THEN 'loss_only'
        ELSE 'renewable_only'
    END AS status
FROM loss l
FULL OUTER JOIN renewable r
    ON l.country_id = r.country_id
   AND l.year = r.year
LEFT JOIN countries c
    ON c.country_id = COALESCE(l.country_id, r.country_id)
ORDER BY country_id, year;
