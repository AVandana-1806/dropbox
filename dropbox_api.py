METRIC = "mulesoft.entity"
APP_ATTR = "entity.id"
STATUS_ATTR = "http.status_code_group"
LATENCY = 'AVG(response_time) AS "avg_ms", PERCENTILE(response_time, 0.95) AS "p95_ms"'
QUERIES = {
    "traffic": Query(METRIC, 'COUNT(requests) AS "requests", LATEST("entity.name") AS "name"', (APP_ATTR, STATUS_ATTR)),
    "latency": Query(METRIC, LATENCY, (APP_ATTR,)),
    "overall": Query(METRIC, LATENCY),
    "hourly": Query(METRIC, 'COUNT(requests) AS "requests"', (STATUS_ATTR,), hourly=True),
    "outbound": Query("mulesoft.app.outbound", 'COUNT(requests) AS "outbound"', (APP_ATTR,)),
    "cpu": Query("mulesoft.app.jvm.cpu", 'AVG(utilization) AS "cpu_avg", MAX(utilization) AS "cpu_max"', (APP_ATTR,)),
}
