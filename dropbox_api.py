    def list_deployments(self, org_id, env_id):
        """Return {deployment_id: app_name} for all CloudHub 2.0 deployments in an environment."""
        items = self._call(
            "GET", f"/amc/application-manager/api/v2/organizations/{org_id}/environments/{env_id}/deployments"
        )["items"]
        return {d["id"]: d["name"] for d in items}
