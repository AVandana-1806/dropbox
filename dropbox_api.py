{"query":"SELECT LATEST(\"entity.id\") AS entityId, LATEST(\"entity.name\") AS name, LATEST(\"app.id\") AS appId, LATEST(\"cluster.id\") AS clusterId FROM \"mulesoft.app.jvm.memory\" WHERE \"sub_org.id\" = 'XXXXX' 
AND \"env.id\" = 'XXXXX' AND \"deployment.id\" = 'XXXXX' AND timestamp BETWEEN 1795381116299 AND 1797973116299 LIMIT 1"}


SELECT LATEST("entity.id") AS entityId FROM "mulesoft.app.jvm.memory" WHERE "sub_org.id" = 'XXXXXXX' AND "env.id" = 'XXXXXX' 
AND "deployment.id" = 'XXXXXXXX' AND timestamp BETWEEN 1795334399999 AND 1797926399999 LIMIT 1
