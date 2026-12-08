{"query":"SELECT timestamp, AVG(\"process_cpu_time\") AS processCpuTime, \"worker.id\" FROM \"mulesoft.app.memory\" WHERE \"sub_org.id\" = 'XXXXXf' AND \"env.id\" = 'xxxxx' AND \"entity.id\" = 'XXXX' AND timestamp BETWEEN 1796700540000 AND 1796704140000 GROUP BY \"worker.id\" ORDER BY timestamp ASC TIMESERIES PT1M LIMIT 60"}

{"query":"SELECT timestamp, COUNT(requests) AS requestVolume FROM \"mulesoft.entity\" WHERE \"sub_org.id\" = 'XXX' AND \"env.id\" = 'xxxx' AND \"entity.id\" = 'XXXX' AND timestamp BETWEEN 1796700540000 AND 1796704140000 ORDER BY timestamp ASC TIMESERIES PT1M LIMIT 60"}

{"query":"SELECT timestamp, COUNT(requests) AS requestVolume FROM \"mulesoft.app.outbound\" WHERE \"sub_org.id\" = 'xxxx' AND \"env.id\" = 'xxxx' AND \"entity.id\" = 'xxxx' AND timestamp BETWEEN 1796700540000 AND 1796704140000 ORDER BY timestamp ASC TIMESERIES PT1M LIMIT 60"}

