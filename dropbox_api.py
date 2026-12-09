    def list_deployments(self, org_id, env_id):
        """Return {deployment_id: app_name} for all CloudHub 2.0 deployments in an environment."""
        items = self._call(
            "GET", f"/amc/application-manager/api/v2/organizations/{org_id}/environments/{env_id}/deployments"
        )["items"]
        return {d["id"]: d["name"] for d in items}


    def to_amql(self, start_ms, end_ms, org_id, env_id, entity_ids):
        """Render the query as AMQL for one time window and set of apps."""
        attrs = ", ".join(f'"{a}"' for a in self.group_by)
        select = ", ".join(p for p in ("timestamp" if self.hourly else "", attrs, self.measures) if p)
        amql = (
            f'SELECT {select} FROM "{self.metric}" '
            f"WHERE timestamp BETWEEN {start_ms} AND {end_ms} "
            f"AND \"sub_org.id\" = '{org_id}' AND \"env.id\" = '{env_id}' "
            f"AND \"{APP_ATTR}\" IN [{', '.join(repr(e) for e in entity_ids)}]"
        )


    "traffic": Query(METRIC, 'COUNT(requests) AS "requests"', (APP_ATTR, STATUS_ATTR)),
