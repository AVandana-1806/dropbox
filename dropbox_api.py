{"query":"SELECT timestamp, AVG(\"heap.total\") AS memory FROM \"mulesoft.app.jvm.memory\" WHERE \"sub_org.id\" = '36768cb3-6e66-4978-8920-fc7358937bdf' AND \"entity.id\" = '99cf0231-d98b-370f-9dc6-db40414e9570' AND type = 'heap' AND pool = 'total-heap' AND timestamp BETWEEN 1796668440000 AND 1796690040000 ORDER BY timestamp ASC TIMESERIES PT15M LIMIT 60"}



{"query":"SELECT timestamp, AVG(utilization) AS cpu, \"worker.id\" AS workerId, LATEST(\"entity.name\") AS name FROM \"mulesoft.app.jvm.cpu\" WHERE \"sub_org.id\" = '36768cb3-6e66-4978-8920-fc7358937bdf' AND \"env.id\" = '6e0b157c-ed97-49f7-a69e-0a514ffff53a' AND \"entity.id\" = '99cf0231-d98b-370f-9dc6-db40414e9570' AND utilization > 0 AND timestamp BETWEEN 1796668440000 AND 1796690040000 GROUP BY \"worker.id\" ORDER BY timestamp ASC TIMESERIES PT15M LIMIT 60"}
