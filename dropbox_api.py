    def map_entities(self, org_id, env_id, deployment_ids, end_ms):
        """Return {deployment_id: entity_id}, one lookup per deployment as the Insights UI does."""
        entities = {}
        for dep_id in deployment_ids:
            amql = (
                'SELECT LATEST("entity.id") AS entityId FROM "mulesoft.app.jvm.memory" '
                f"WHERE \"sub_org.id\" = '{org_id}' AND \"env.id\" = '{env_id}' AND \"deployment.id\" = '{dep_id}' "
                f"AND timestamp BETWEEN {end_ms - ENTITY_LOOKBACK_MS} AND {end_ms} LIMIT 1"
            )
            rows = self._call("POST", "/observability/api/v1/metrics:search", {"query": amql})["data"]
            if rows and rows[0].get("entityId"):
                entities[dep_id] = str(rows[0]["entityId"])
            else:
                LOGGER.debug("No entity for deployment %s: %s", dep_id, rows)
        return entities
