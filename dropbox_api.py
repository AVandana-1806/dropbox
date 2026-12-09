"""MuleSoft Prod Health Report

Daily Lambda that pulls CloudHub 2.0 metrics for one environment from the
Anypoint Monitoring Metrics API (AMQL) and emails an HTML summary plus a CSV.

Events:
    {}                          report on yesterday (REPORT_TIMEZONE)
    {"date": "YYYY-MM-DD"}      report on a specific day
    {"action": "describe"}      log the attributes/measurements of each metric type
"""
import csv
import html
import io
import json
import logging
import os
from collections import defaultdict
from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import boto3
import urllib3
from urllib3.util.retry import Retry

from email_client import EmailClient

LOGGER = logging.getLogger(__name__)


def _configure_logging():
    logging.getLogger().setLevel(logging.INFO)
    logging.getLogger("botocore").setLevel(logging.WARNING)


_configure_logging()


@dataclass(frozen=True)
class Config:
    """Runtime settings loaded from environment variables and the Anypoint secret."""

    client_id: str
    client_secret: str = field(repr=False)
    org_id: str
    env_id: str
    env_name: str
    sender: str
    recipients: tuple[str, ...]
    base_url: str = "https://anypoint.mulesoft.com"
    timezone: str = "America/Los_Angeles"
    cpu_warn: float = 80
    cpu_crit: float = 90
    error_rate_warn: float = 0.5
    error_rate_crit: float = 1.0
    p95_warn_ms: float = 2000
    p95_crit_ms: float = 5000

    @classmethod
    def from_env(cls):
        """Build config from environment variables and the Anypoint secret."""
        env = os.environ
        secret = json.loads(
            SESSION.client("secretsmanager").get_secret_value(SecretId=env["ANYPOINT_SECRET_ID"])["SecretString"]
        )
        return cls(
            client_id=secret["client_id"],
            client_secret=secret["client_secret"],
            org_id=secret["org_id"],
            env_id=env["ANYPOINT_ENV_ID"],
            env_name=env.get("ANYPOINT_ENV_NAME", "Production"),
            sender=env["REPORT_SENDER"],
            recipients=tuple(r.strip() for r in env["REPORT_RECIPIENTS"].split(",") if r.strip()),
            base_url=env.get("ANYPOINT_BASE_URL", cls.base_url),
            timezone=env.get("REPORT_TIMEZONE", cls.timezone),
            cpu_warn=float(env.get("CPU_WARN", cls.cpu_warn)),
            cpu_crit=float(env.get("CPU_CRIT", cls.cpu_crit)),
            error_rate_warn=float(env.get("ERROR_RATE_WARN", cls.error_rate_warn)),
            error_rate_crit=float(env.get("ERROR_RATE_CRIT", cls.error_rate_crit)),
            p95_warn_ms=float(env.get("P95_WARN_MS", cls.p95_warn_ms)),
            p95_crit_ms=float(env.get("P95_CRIT_MS", cls.p95_crit_ms)),
        )


SESSION = boto3.Session()
CONFIG = Config.from_env()
TZ = ZoneInfo(CONFIG.timezone)
TEMPLATE = Path(__file__).with_name("template.html").read_text(encoding="utf-8")

SEVERITY = {"OK": 0, "WARN": 1, "CRIT": 2}
# status -> (foreground, background, border, label)
STATUS_STYLE = {
    "OK": ("#16a34a", "#f0fdf4", "#bbf7d0", "HEALTHY"),
    "WARN": ("#d97706", "#fffbeb", "#fde68a", "WARNING"),
    "CRIT": ("#dc2626", "#fef2f2", "#fecaca", "CRITICAL"),
}


@dataclass(frozen=True)
class Query:
    """One AMQL query against a metric type."""

    metric: str
    measures: str
    group_by: tuple[str, ...] = ()
    hourly: bool = False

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
        if attrs:
            amql += f" GROUP BY {attrs}"
        if self.hourly:
            amql += " TIMESERIES PT1H"
        return amql


# Confirmed from Insights UI: entity.id (looked up from deployment.id), requests, utilization.
# Still unconfirmed: STATUS_ATTR and response_time.
METRIC = "mulesoft.entity"
APP_ATTR = "entity.id"
STATUS_ATTR = "http.status_code_group"
LATENCY = 'AVG(response_time) AS "avg_ms", PERCENTILE(response_time, 0.95) AS "p95_ms"'
ENTITY_LOOKBACK_MS = 30 * 24 * 3600 * 1000
QUERIES = {
    "traffic": Query(METRIC, 'COUNT(requests) AS "requests"', (APP_ATTR, STATUS_ATTR)),
    "latency": Query(METRIC, LATENCY, (APP_ATTR,)),
    "overall": Query(METRIC, LATENCY),
    "hourly": Query(METRIC, 'COUNT(requests) AS "requests"', (STATUS_ATTR,), hourly=True),
    "outbound": Query("mulesoft.app.outbound", 'COUNT(requests) AS "outbound"', (APP_ATTR,)),
    "cpu": Query("mulesoft.app.jvm.cpu", 'AVG(utilization) AS "cpu_avg", MAX(utilization) AS "cpu_max"', (APP_ATTR,)),
}


class AnypointError(RuntimeError):
    """Raised when an Anypoint API call fails."""


class AnypointClient:
    """Minimal client for Anypoint auth and the Observability Metrics API."""

    PAGE_SIZE = 1000

    def __init__(self, base_url, client_id, client_secret):
        self._base_url = base_url.rstrip("/")
        self._http = urllib3.PoolManager(
            retries=Retry(
                total=3,
                backoff_factor=2,
                status_forcelist=(429, 502, 503, 504),
                allowed_methods=None,
                raise_on_status=False,
            ),
            timeout=urllib3.Timeout(connect=5, read=60),
        )
        self._token = None
        self._token = self._call(
            "POST",
            "/accounts/api/v2/oauth2/token",
            {"grant_type": "client_credentials", "client_id": client_id, "client_secret": client_secret},
        )["access_token"]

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

    def list_deployments(self, org_id, env_id):
        """Return {deployment_id: app_name} for all CloudHub 2.0 deployments in an environment."""
        items = self._call(
            "GET", f"/amc/application-manager/api/v2/organizations/{org_id}/environments/{env_id}/deployments"
        )["items"]
        return {d["id"]: d["name"] for d in items}

    def map_entities(self, org_id, env_id, deployment_ids, end_ms):
        """Return {deployment_id: entity_id}, looked up over the 30 days before end_ms."""
        ids = ", ".join(repr(d) for d in deployment_ids)
        rows = self.search(
            'SELECT "deployment.id", LATEST("entity.id") AS "entity_id" FROM "mulesoft.app.jvm.memory" '
            f"WHERE \"sub_org.id\" = '{org_id}' AND \"env.id\" = '{env_id}' AND \"deployment.id\" IN [{ids}] "
            f'AND timestamp BETWEEN {end_ms - ENTITY_LOOKBACK_MS} AND {end_ms} GROUP BY "deployment.id"'
        )
        return {str(_field(r, "deployment.id")): str(r["entity_id"]) for r in rows if r.get("entity_id")}

    def describe(self, metric):
        """Return the attributes and measurements of a metric type."""
        return self._call("GET", f"/observability/api/v1/metric_types/{metric}:describe")

    def _call(self, method, path, payload=None, query=None):
        url = f"{self._base_url}{path}"
        if query:
            url += f"?{urlencode(query)}"
        headers = {"Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        resp = self._http.request(
            method, url, body=json.dumps(payload) if payload else None, headers=headers
        )
        if resp.status >= 400:
            raise AnypointError(f"{method} {path} -> {resp.status}: {resp.data[:500].decode(errors='replace')}")
        return json.loads(resp.data)


@dataclass
class AppStats:
    """Daily metrics and health status for one app."""

    name: str
    requests: int = 0
    errors_4xx: int = 0
    errors_5xx: int = 0
    avg_ms: float = 0.0
    p95_ms: float = 0.0
    outbound: int = 0
    cpu_avg: float = 0.0
    cpu_max: float = 0.0
    status: str = "OK"
    reasons: list[str] = field(default_factory=list)

    @property
    def error_rate(self):
        """Percent of requests that returned 5xx."""
        return _pct(self.errors_5xx, self.requests)

    def evaluate(self, cfg):
        """Set status and reasons from the configured thresholds."""
        for label, value, warn, crit, unit in (
            ("CPU max", self.cpu_max, cfg.cpu_warn, cfg.cpu_crit, "%"),
            ("5xx rate", self.error_rate, cfg.error_rate_warn, cfg.error_rate_crit, "%"),
            ("p95", self.p95_ms, cfg.p95_warn_ms, cfg.p95_crit_ms, " ms"),
        ):
            level = "CRIT" if value >= crit else "WARN" if value >= warn else None
            if not level:
                continue
            limit = crit if level == "CRIT" else warn
            self.reasons.append(f"{label} {value:,.1f}{unit} (threshold {limit:,g}{unit})")
            if SEVERITY[level] > SEVERITY[self.status]:
                self.status = level


class HealthReport:
    """Aggregate query results into per-app stats and render the email."""

    def __init__(self, cfg, day, results, names):
        self.cfg = cfg
        self.day = day
        self.apps = self._build_apps(results, names)
        self.hourly = self._build_hourly(results["hourly"])
        self.status_mix = self._build_status_mix(results["traffic"])
        overall = results["overall"][0] if results["overall"] else {}
        self.avg_ms = _num(overall, "avg_ms")
        self.p95_ms = _num(overall, "p95_ms")

    @property
    def status(self):
        """Worst status across all apps."""
        return max((a.status for a in self.apps.values()), key=SEVERITY.get, default="OK")

    @property
    def subject(self):
        """Email subject line."""
        return f"[{STATUS_STYLE[self.status][3]}] MuleSoft {self.cfg.env_name} health report - {self.day:%a %b %d, %Y}"

    def to_html(self):
        """Render the HTML email body."""
        counts = {s: sum(1 for a in self.apps.values() if a.status == s) for s in SEVERITY}
        fg, bg, border, label = STATUS_STYLE[self.status]
        total = sum(a.requests for a in self.apps.values())
        errors = sum(a.errors_5xx for a in self.apps.values())
        peak_hour, (peak_requests, _) = max(self.hourly.items(), key=lambda kv: kv[1][0])
        c = self.cfg
        return TEMPLATE.format(
            env_name=html.escape(c.env_name),
            report_date=f"{self.day:%a, %b %d, %Y}",
            tz_name=datetime.combine(self.day, time.min, TZ).strftime("%Z"),
            app_count=len(self.apps),
            banner_fg=fg,
            banner_bg=bg,
            banner_border=border,
            banner_label=label,
            healthy=counts["OK"],
            warning=counts["WARN"],
            critical=counts["CRIT"],
            total_requests=_compact(total),
            error_rate=f"{_pct(errors, total):.2f}%",
            errors_5xx=f"{errors:,}",
            avg_ms=f"{self.avg_ms:,.0f}",
            p95_ms=f"{self.p95_ms:,.0f}",
            peak_hour=f"{peak_hour:02d}:00",
            peak_requests=_compact(peak_requests),
            peak_rps=f"{peak_requests / 3600:.0f}",
            hourly_bars=self._hourly_bars(),
            error_spikes=self._error_spikes(),
            attention_rows=self._attention_rows(),
            app_rows=self._app_rows(),
            status_mix_rows=self._status_mix_rows(),
            thresholds=(
                f"CPU {c.cpu_warn:g}/{c.cpu_crit:g}% · 5xx rate {c.error_rate_warn:g}/{c.error_rate_crit:g}% · "
                f"p95 {c.p95_warn_ms:,.0f}/{c.p95_crit_ms:,.0f} ms (warn/crit)"
            ),
            generated_at=datetime.now(TZ).strftime("%Y-%m-%d %H:%M %Z"),
        )

    def to_csv(self):
        """Render per-app stats as CSV bytes."""
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=[f.name for f in fields(AppStats)] + ["error_rate"])
        writer.writeheader()
        for stats in self._sorted_apps():
            row = {k: round(v, 2) if isinstance(v, float) else v for k, v in asdict(stats).items()}
            row["reasons"] = "; ".join(stats.reasons)
            row["error_rate"] = round(stats.error_rate, 3)
            writer.writerow(row)
        return buf.getvalue().encode()

    def _build_apps(self, results, names):
        apps = {entity_id: AppStats(name) for entity_id, name in names.items()}

        def app(row):
            entity_id = str(_field(row, APP_ATTR))
            return apps.setdefault(entity_id, AppStats(entity_id))

        for row in results["traffic"]:
            stats, count = app(row), int(_num(row, "requests"))
            stats.requests += count
            group = str(_field(row, STATUS_ATTR) or "")
            if group.startswith("4"):
                stats.errors_4xx += count
            elif group.startswith("5"):
                stats.errors_5xx += count
        for row in results["latency"]:
            stats = app(row)
            stats.avg_ms, stats.p95_ms = _num(row, "avg_ms"), _num(row, "p95_ms")
        for row in results["outbound"]:
            app(row).outbound = int(_num(row, "outbound"))
        for row in results["cpu"]:
            stats = app(row)
            stats.cpu_avg, stats.cpu_max = _num(row, "cpu_avg"), _num(row, "cpu_max")

        for stats in apps.values():
            stats.evaluate(self.cfg)
        return apps

    @staticmethod
    def _build_hourly(rows):
        hours = {h: [0, 0] for h in range(24)}
        for row in rows:
            hour = datetime.fromtimestamp(_num(row, "timestamp") / 1000, TZ).hour
            count = int(_num(row, "requests"))
            hours[hour][0] += count
            if str(_field(row, STATUS_ATTR) or "").startswith("5"):
                hours[hour][1] += count
        return hours

    @staticmethod
    def _build_status_mix(rows):
        mix = defaultdict(int)
        for row in rows:
            mix[str(_field(row, STATUS_ATTR) or "?")[:1]] += int(_num(row, "requests"))
        return mix

    def _sorted_apps(self):
        return sorted(self.apps.values(), key=lambda a: (-SEVERITY[a.status], -a.requests))

    def _hourly_bars(self):
        peak = max((req for req, _ in self.hourly.values()), default=0) or 1
        cells = []
        for req, err in self.hourly.values():
            height = max(2, round(80 * req / peak))
            spike = (
                '<tr><td height="4" bgcolor="#dc2626" style="height:4px;font-size:0;line-height:0;">&nbsp;</td></tr>'
                if req and _pct(err, req) >= self.cfg.error_rate_crit
                else ""
            )
            cells.append(
                '<td valign="bottom" style="padding:0 1px;">'
                f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{spike}'
                f'<tr><td height="{height}" bgcolor="#3b82f6" style="height:{height}px;font-size:0;line-height:0;">'
                "&nbsp;</td></tr></table></td>"
            )
        return "".join(cells)

    def _error_spikes(self):
        spikes = [
            f"{hour:02d}:00 ({_pct(err, req):.1f}%)"
            for hour, (req, err) in self.hourly.items()
            if req and _pct(err, req) >= self.cfg.error_rate_crit
        ]
        return ", ".join(spikes) or "none"

    def _attention_rows(self):
        flagged = [a for a in self._sorted_apps() if a.status != "OK"]
        if not flagged:
            return '<tr><td style="padding:8px 10px;color:#16a34a;">Nothing over threshold.</td></tr>'
        rows = []
        for stats in flagged:
            fg, bg, _, label = STATUS_STYLE[stats.status]
            rows.append(
                f'<tr><td bgcolor="{bg}" style="padding:8px 10px;border-left:4px solid {fg};background:{bg};">'
                f"<b>{html.escape(stats.name)}</b> &mdash; {label} · {html.escape(' · '.join(stats.reasons))}"
                '</td></tr><tr><td height="6" style="height:6px;font-size:0;line-height:0;">&nbsp;</td></tr>'
            )
        return "".join(rows)

    def _app_rows(self):
        td = 'style="padding:6px;border-bottom:1px solid #f3f4f6;"'
        rows = []
        for a in self._sorted_apps():
            fg = STATUS_STYLE[a.status][0]
            rows.append(
                "<tr>"
                f"<td {td}><b>{html.escape(a.name)}</b></td>"
                f'<td align="right" {td}>{a.requests:,}</td>'
                f'<td align="right" {td}>{a.errors_4xx:,}</td>'
                f'<td align="right" {td}>{a.errors_5xx:,}</td>'
                f'<td align="right" {td}>{a.error_rate:.2f}%</td>'
                f'<td align="right" {td}>{a.avg_ms:,.0f} / {a.p95_ms:,.0f}</td>'
                f'<td align="right" {td}>{a.outbound:,}</td>'
                f'<td align="right" {td}>{a.cpu_avg:.1f}% / {a.cpu_max:.1f}%</td>'
                f'<td align="center" bgcolor="{fg}" style="padding:6px;color:#ffffff;font-size:10px;font-weight:600;">'
                f"{a.status}</td>"
                "</tr>"
            )
        return "".join(rows)

    def _status_mix_rows(self):
        total = sum(self.status_mix.values())
        rows = []
        for group, color in (("2", "#16a34a"), ("4", "#f59e0b"), ("5", "#dc2626")):
            pct = _pct(self.status_mix.get(group, 0), total)
            rows.append(
                f'<tr><td style="padding:3px 0;width:40px;">{group}xx</td><td>'
                f'<table role="presentation" width="{max(1, round(pct))}%" cellpadding="0" cellspacing="0"><tr>'
                f'<td height="10" bgcolor="{color}" style="height:10px;font-size:0;line-height:0;">&nbsp;</td>'
                f'</tr></table></td><td align="right" style="width:60px;">{pct:.2f}%</td></tr>'
            )
        return "".join(rows)


def _field(row, name):
    return row.get(name, row.get(name.rsplit(".", 1)[-1]))


def _num(row, name):
    return float(_field(row, name) or 0)


def _pct(part, whole):
    return 100 * part / whole if whole else 0.0


def _compact(n):
    for size, suffix in ((1_000_000, "M"), (1_000, "K")):
        if n >= size:
            return f"{n / size:.2f}".rstrip("0").rstrip(".") + suffix
    return str(n)


def _day_window(day):
    start = datetime.combine(day, time.min, TZ)
    end = datetime.combine(day + timedelta(days=1), time.min, TZ)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000) - 1


def lambda_handler(event, _context):
    """Send the daily health report, or describe the metric types in use."""
    event = event or {}
    client = AnypointClient(CONFIG.base_url, CONFIG.client_id, CONFIG.client_secret)

    if event.get("action") == "describe":
        schemas = {m: client.describe(m) for m in sorted({q.metric for q in QUERIES.values()})}
        LOGGER.info("Metric type schemas:\n%s", json.dumps(schemas, indent=2))
        return schemas

    day = date.fromisoformat(event["date"]) if "date" in event else datetime.now(TZ).date() - timedelta(days=1)
    start_ms, end_ms = _day_window(day)
    LOGGER.info("Building %s report for %s", CONFIG.env_name, day)

    deployments = client.list_deployments(CONFIG.org_id, CONFIG.env_id)
    entities = client.map_entities(CONFIG.org_id, CONFIG.env_id, deployments, end_ms)
    names = {entities[dep_id]: name for dep_id, name in deployments.items() if dep_id in entities}
    LOGGER.info("Found %d deployments in %s, %d with metrics", len(deployments), CONFIG.env_name, len(names))
    missing = sorted(name for dep_id, name in deployments.items() if dep_id not in entities)
    if missing:
        LOGGER.warning("No metrics in the last 30 days for: %s", ", ".join(missing))

    results = {}
    for name, query in QUERIES.items():
        amql = query.to_amql(start_ms, end_ms, CONFIG.org_id, CONFIG.env_id, names)
        results[name] = client.search(amql)
        LOGGER.info("Query %s returned %d rows", name, len(results[name]))

    report = HealthReport(CONFIG, day, results, names)
    EmailClient(SESSION, CONFIG.sender).send(
        CONFIG.recipients,
        report.subject,
        report.to_html(),
        {f"{CONFIG.env_name.lower()}_health_{day}.csv": report.to_csv()},
    )
    return {"date": str(day), "apps": len(report.apps), "status": report.status}
