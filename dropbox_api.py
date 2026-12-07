"latency": Query(
    "mulesoft.app",
    'avg(response_time) AS "avg_ms", percentile(response_time, 0.95) AS "p95_ms"',
    (APP_ATTR,),
),
"overall": Query("mulesoft.app", 'avg(response_time) AS "avg_ms", percentile(response_time, 0.95) AS "p95_ms"'),
