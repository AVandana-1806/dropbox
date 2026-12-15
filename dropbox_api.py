"""Pipeline Alert Notification
==============================

Formats CloudWatch alarm notifications for the CloudWatch-to-Splunk log
pipeline into an HTML email and sends it via SES. Subscribed to the alarm
SNS topic; only ALARM transitions are sent, recoveries are ignored.

Environment variables:
    FROM_EMAIL             SES-verified sender (required)
    TO_EMAILS              comma-separated recipients (required)
    ENVIRONMENT            label shown in the header, e.g. dev01 (required)
    DELIVERY_STREAM_NAME   Firehose stream to report on (required)
    TRANSFORM_FUNCTION     transform Lambda name (required)
    METRIC_NAMESPACE       the pipeline's EMF namespace
                           (default: CloudWatchSplunkIngest)
    TEMPLATE_PATH          default: alert_email.html
"""

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def _configure_logging() -> None:
    logger.setLevel(logging.INFO)
    for name in ("boto3", "botocore", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)


_configure_logging()

ROW = (
    "<tr>"
    "<td>{stage}</td>"
    "<td>{signal}</td>"
    "<td{highlight}>{value}</td>"
    "</tr>"
)
ALERT_CELL = ' class="alert"'


@dataclass
class Config:
    """Runtime configuration read from environment variables."""

    from_email: str
    to_emails: list[str]
    environment: str
    delivery_stream: str
    transform_function: str
    metric_namespace: str
    template_path: Path
    region: str = field(default_factory=lambda: os.environ["AWS_REGION"])

    @classmethod
    def from_env(cls) -> "Config":
        """Build config from the Lambda environment."""
        return cls(
            from_email=os.environ["FROM_EMAIL"],
            to_emails=[
                address.strip()
                for address in os.environ["TO_EMAILS"].split(",")
                if address.strip()
            ],
            environment=os.environ["ENVIRONMENT"],
            delivery_stream=os.environ["DELIVERY_STREAM_NAME"],
            transform_function=os.environ["TRANSFORM_FUNCTION"],
            metric_namespace=os.environ.get(
                "METRIC_NAMESPACE", "CloudWatchSplunkIngest"
            ),
            template_path=Path(os.environ.get("TEMPLATE_PATH", "alert_email.html")),
        )


class AlarmContext:
    """Collect the signals that explain the alarm that fired."""

    def __init__(self, config: Config, cloudwatch_client) -> None:
        self._config = config
        self._cloudwatch = cloudwatch_client
        # Signals worth showing beside an alarm, keyed by the alarming
        # namespace. Each entry is (stage, label, namespace, metric, statistic).
        # The metric that fired is always the first row, added in rows().
        custom = config.metric_namespace
        self._related = {
            "AWS/Lambda": (
                ("Transform Lambda", "Invocations",
                 "AWS/Lambda", "Invocations", "Sum"),
                ("Transform Lambda", "Function errors",
                 "AWS/Lambda", "Errors", "Sum"),
                ("Transform Lambda", "Throttles",
                 "AWS/Lambda", "Throttles", "Sum"),
                ("Transform Lambda", "Records re-ingested",
                 custom, "Reingested", "Sum"),
            ),
            custom: (
                ("Transform Lambda", "Records failed transform",
                 custom, "ProcessingFailed", "Sum"),
                ("Transform Lambda", "Records re-ingested",
                 custom, "Reingested", "Sum"),
                ("Firehose", "Records received",
                 "AWS/Firehose", "IncomingRecords", "Sum"),
            ),
            "AWS/Firehose": (
                ("Firehose", "Records received",
                 "AWS/Firehose", "IncomingRecords", "Sum"),
                ("Firehose to Splunk", "Delivery success",
                 "AWS/Firehose", "DeliveryToSplunk.Success", "Average"),
                ("Firehose to Splunk", "Data freshness",
                 "AWS/Firehose", "DeliveryToSplunk.DataFreshness", "Maximum"),
            ),
        }

    def rows(self, alarm: dict) -> str:
        """Render context rows for the alarmed metric, over its own window."""
        trigger = alarm.get("Trigger", {})
        namespace = trigger.get("Namespace", "")
        metric = trigger.get("MetricName", "")
        if not namespace or not metric:
            return ""

        minutes = self._minutes(trigger)
        window = f"{minutes} min" if minutes < 60 else f"{minutes // 60}h"
        specs = [("Alarmed metric", metric, namespace, metric, self._stat(trigger))]
        specs += [
            spec for spec in self._related.get(namespace, ()) if spec[3] != metric
        ]

        values = self._fetch(specs, minutes, self._evaluated_at(alarm))
        return "\n".join(
            ROW.format(
                stage=stage,
                signal=f"{label} ({window})",
                value=self._format(name, values.get(f"q{index}", 0.0)),
                # The alarmed metric is the one that crossed; flag it so the
                # reader sees which number this email is actually about.
                highlight=ALERT_CELL if index == 0 else "",
            )
            for index, (stage, label, _, name, _) in enumerate(specs)
        )

    @staticmethod
    def _evaluated_at(alarm: dict) -> datetime:
        # Anchor the window to when the alarm evaluated, not to now: by the
        # time this renders, a window ending now covers different datapoints
        # than the one that crossed the threshold.
        stamp = alarm.get("StateChangeTime", "")
        try:
            return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S.%f%z")
        except ValueError:
            return datetime.now(timezone.utc)

    def _fetch(self, specs: list[tuple], minutes: int, end: datetime) -> dict:
        start = end - timedelta(minutes=minutes)
        period = max(60, minutes * 60)
        queries = [
            self._query(f"q{index}", namespace, metric, stat, period)
            for index, (_, _, namespace, metric, stat) in enumerate(specs)
        ]
        response = self._cloudwatch.get_metric_data(
            MetricDataQueries=queries, StartTime=start, EndTime=end
        )
        return {
            item["Id"]: (sum(item["Values"]) if item["Values"] else 0.0)
            for item in response["MetricDataResults"]
        }

    def _query(self, query_id: str, namespace: str, metric: str,
               stat: str, period: int) -> dict:
        metric_spec: dict = {"Namespace": namespace, "MetricName": metric}
        dimension = self._dimension(namespace)
        if dimension:
            metric_spec["Dimensions"] = [
                {"Name": dimension[0], "Value": dimension[1]}
            ]
        return {
            "Id": query_id,
            "MetricStat": {"Metric": metric_spec, "Period": period, "Stat": stat},
        }

    def _dimension(self, namespace: str) -> tuple[str, str] | None:
        if namespace == "AWS/Lambda":
            return ("FunctionName", self._config.transform_function)
        if namespace == "AWS/Firehose":
            return ("DeliveryStreamName", self._config.delivery_stream)
        return None

    @staticmethod
    def _minutes(trigger: dict) -> int:
        period = int(trigger.get("Period") or 300)
        periods = int(trigger.get("EvaluationPeriods") or 1)
        return max(1, period * periods // 60)

    @staticmethod
    def _stat(trigger: dict) -> str:
        return (trigger.get("ExtendedStatistic")
                or str(trigger.get("Statistic", "Sum")).title())

    @staticmethod
    def _format(metric: str, value: float) -> str:
        if metric.endswith(".Success"):
            return f"{value * 100:.2f}%"
        if "DataFreshness" in metric or metric == "Duration":
            return f"{value:,.0f}s"
        return f"{value:,.0f}"


class AlertEmail:
    """Render and send the alarm email."""

    def __init__(self, config: Config, ses_client) -> None:
        self._config = config
        self._ses = ses_client
        self._template = config.template_path.read_text(encoding="utf-8")

    def send(self, alarm: dict, state_rows: str, topic_arn: str = "") -> str:
        """Send the formatted alert; return the SES message id."""
        name = alarm["AlarmName"]
        trigger = alarm.get("Trigger", {})
        severity = self._severity(topic_arn)
        body = self._template.format(
            severity=severity,
            severity_label=severity.title(),
            alarm_name=name,
            environment=self._config.environment,
            region=self._config.region,
            timestamp=alarm.get("StateChangeTime", ""),
            summary=alarm.get("AlarmDescription") or "No description configured.",
            metric_name=trigger.get("MetricName", "n/a"),
            namespace=trigger.get("Namespace", "n/a"),
            condition=self._condition(trigger),
            reason=alarm.get("NewStateReason", ""),
            state_rows=state_rows,
            alarm_url=self._alarm_url(name),
            logs_url=self._logs_url(),
        )
        response = self._ses.send_email(
            Source=self._config.from_email,
            Destination={"ToAddresses": self._config.to_emails},
            Message={
                "Subject": {"Data": f"[{self._config.environment}] Pipeline alert: {name}"},
                "Body": {"Html": {"Data": body}},
            },
        )
        return response["MessageId"]

    @staticmethod
    def _severity(topic_arn: str) -> str:
        """Severity is the topic the alarm published to, not the alarm name."""
        return "warning" if topic_arn.endswith("-warnings") else "failure"

    COMPARISONS = {
        "GreaterThanThreshold": "more than",
        "GreaterThanOrEqualToThreshold": "at least",
        "LessThanThreshold": "fewer than",
        "LessThanOrEqualToThreshold": "at most",
    }

    @classmethod
    def _condition(cls, trigger: dict) -> str:
        if not trigger:
            return "n/a"
        minutes = (int(trigger.get("Period") or 300)
                   * int(trigger.get("EvaluationPeriods") or 1) // 60)
        window = f"{minutes} minutes" if minutes < 60 else f"{minutes // 60} hour(s)"
        comparison = cls.COMPARISONS.get(
            trigger.get("ComparisonOperator", ""),
            trigger.get("ComparisonOperator", ""),
        )
        return (
            f"{trigger.get('MetricName', 'metric')} was {comparison} "
            f"{float(trigger.get('Threshold', 0)):g} over {window}"
        )

    def _alarm_url(self, name: str) -> str:
        region = self._config.region
        return (
            f"https://{region}.console.aws.amazon.com/cloudwatch/home"
            f"?region={region}#alarmsV2:alarm/{name}"
        )

    def _logs_url(self) -> str:
        region = self._config.region
        group = f"/aws/lambda/{self._config.transform_function}".replace("/", "$252F")
        return (
            f"https://{region}.console.aws.amazon.com/cloudwatch/home"
            f"?region={region}#logsV2:log-groups/log-group/{group}"
        )


CONFIG = Config.from_env()
SESSION = boto3.Session()
CLOUDWATCH_CLIENT = SESSION.client("cloudwatch")
SES_CLIENT = SESSION.client("ses")


def handler(event: dict, context: object) -> dict:
    """SNS entry point: send an email for each ALARM transition."""
    sent = 0
    for record in event.get("Records", []):
        try:
            alarm = json.loads(record["Sns"]["Message"])
        except (KeyError, ValueError) as exc:
            logger.error("unparseable SNS record: %s", exc)
            continue

        if alarm.get("NewStateValue") != "ALARM":
            logger.info("ignoring %s transition for %s",
                        alarm.get("NewStateValue"), alarm.get("AlarmName"))
            continue

        try:
            state_rows = AlarmContext(CONFIG, CLOUDWATCH_CLIENT).rows(alarm)
            message_id = AlertEmail(CONFIG, SES_CLIENT).send(
                alarm, state_rows, record["Sns"].get("TopicArn", "")
            )
        except (ClientError, KeyError) as exc:
            logger.exception("could not send alert for %s: %s",
                             alarm.get("AlarmName"), exc)
            continue
        sent += 1
        logger.info("alert sent for %s (%s)", alarm["AlarmName"], message_id)

    return {"sent": sent}
