def search(self, amql):
    """Run an AMQL query and return all rows across pages."""
    rows, offset = [], 0
    while True:
        page = self._call(
            "POST",
            "/observability/api/v1/metrics:search",
            {"query": f"{amql} LIMIT {self.PAGE_SIZE} OFFSET {offset}"},
        )["data"]
        rows.extend(page)
        if len(page) < self.PAGE_SIZE:
            return rows
        offset += self.PAGE_SIZE
