{"query":"SELECT LATEST(\"entity.id\") AS entityId, LATEST(\"entity.name\") AS name, LATEST(\"app.id\") AS appId, LATEST(\"cluster.id\") AS 
clusterId FROM \"mulesoft.app.jvm.memory\" WHERE \"sub_org.id\" = 'xxxx' AND \"env.id\" = 'xxxx' 
AND \"deployment.id\" = 'xxxx' AND timestamp BETWEEN 1794167715010 AND 1796759715010 LIMIT 1"}
