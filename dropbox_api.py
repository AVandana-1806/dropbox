    def map_entities(self, org_id, env_id, deployment_ids, end_ms):
        """Return {deployment_id: entity_id}, looked up over the 30 days before end_ms."""
        ids = ", ".join(repr(d) for d in deployment_ids)
        rows = self.search(
            'SELECT "deployment.id", LATEST("entity.id") AS "entity_id" FROM "mulesoft.app.jvm.memory" '
            f"WHERE \"sub_org.id\" = '{org_id}' AND \"env.id\" = '{env_id}' AND \"deployment.id\" IN [{ids}] "
            f'AND timestamp BETWEEN {end_ms - ENTITY_LOOKBACK_MS} AND {end_ms} GROUP BY "deployment.id"'
        )
        return {str(_field(r, "deployment.id")): str(r["entity_id"]) for r in rows if r.get("entity_id")}
