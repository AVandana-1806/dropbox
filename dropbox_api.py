"""S3 Failed-Event Replay
=========================

Scheduled recovery Lambda for the CloudWatch-to-Splunk pipeline. Scans the
Firehose failure prefix in the backup bucket, oldest objects first, and puts
the records inside back into the delivery stream.

Everything replayable goes back through Firehose. The Lambda never talks to
Splunk: Firehose reaches it over an allowlisted or VPC path that a Lambda has
no route to, and the stream already does the delivery.

A record is replayable when its payload is a gzipped CloudWatch envelope, so
the transform can process it the same way it would a live record. Anything
else - a transform-rejected record, or a payload already converted to HEC
lines - is quarantined, because re-ingesting it would fail identically and
Firehose would write it straight back to the failure prefix.

Each re-ingested envelope carries a replayAttempts count. Firehose writes a
repeat failure as a new object with no link to the old one, so the count
inside the record is the only way to stop a record cycling S3 -> Firehose ->
S3 on every run. The transform ignores the key and never sends it to Splunk.

Outcomes per object, all-or-nothing:
    replayed/    every record was replayable; put back and moved here
    quarantine/  a record was permanent, not an envelope, or already replayed
                 MAX_REPLAY_ATTEMPTS times; object moved here untouched
    (stays put)  a transient failure; retried on the next scheduled run

Environment variables:
    BUCKET_NAME            backup bucket (required)
    DELIVERY_STREAM_NAME   Firehose stream for re-ingestion (required)
    FAILED_PREFIXES        comma-separated prefixes Firehose writes failures
                           to, e.g. failed-events/,splunk-failed/ (required)
    REPLAYED_PREFIX        default: replayed/
    QUARANTINE_PREFIX      default: quarantine/
    PERMANENT_ERROR_CODES  comma-separated errorCodes that mean the transform
                           rejected the record; quarantined, never re-ingested
                           (default: Lambda.ProcessingFailedStatus)
    MAX_OBJECTS_PER_RUN    default: 200
    MIN_AGE_MINUTES        default: 15 (leave room for Firehose's own retries)
    MAX_REPLAY_ATTEMPTS    default: 2 (then quarantined for a human to check)
"""

import base64
import gzip
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def _configure_logging() -> None:
    logger.setLevel(logging.INFO)
    for name in ("boto3", "botocore"):
        logging.getLogger(name).setLevel(logging.WARNING)


_configure_logging()

GZIP_MAGIC = b"\x1f\x8b"
REPLAY_ATTEMPT_KEY = "replayAttempts"
FIREHOSE_BATCH_RECORDS = 500
FIREHOSE_BATCH_BYTES = 3_500_000
TIME_GUARD_MS = 30_000


@dataclass
class ReplayConfig:
    """Runtime configuration read from environment variables."""

    bucket: str
    failed_prefixes: tuple[str, ...]
    replayed_prefix: str
    quarantine_prefix: str
    permanent_error_codes: frozenset[str]
    delivery_stream: str
    max_objects: int
    min_age_minutes: int
    max_replay_attempts: int

    @classmethod
    def from_env(cls) -> "ReplayConfig":
        """Build config from the Lambda environment."""
        codes = os.environ.get("PERMANENT_ERROR_CODES",
                               "Lambda.ProcessingFailedStatus")
        return cls(
            bucket=os.environ["BUCKET_NAME"],
            failed_prefixes=tuple(
                prefix.strip()
                for prefix in os.environ["FAILED_PREFIXES"].split(",")
                if prefix.strip()
            ),
            replayed_prefix=os.environ.get("REPLAYED_PREFIX", "replayed/"),
            quarantine_prefix=os.environ.get("QUARANTINE_PREFIX", "quarantine/"),
            permanent_error_codes=frozenset(
                code.strip() for code in codes.split(",") if code.strip()
            ),
            delivery_stream=os.environ["DELIVERY_STREAM_NAME"],
            max_objects=int(os.environ.get("MAX_OBJECTS_PER_RUN", "200")),
            min_age_minutes=int(os.environ.get("MIN_AGE_MINUTES", "15")),
            max_replay_attempts=int(
                os.environ.get("MAX_REPLAY_ATTEMPTS", "2")
            ),
        )


class FailedObjectStore:
    """List, read, and relocate failed-event objects in the backup bucket."""

    def __init__(self, config: ReplayConfig, s3_client) -> None:
        self._config = config
        self._s3 = s3_client

    def eligible_keys(self, limit: int) -> list[str]:
        """Return replayable keys under the failure prefix, oldest first."""
        if limit <= 0:
            return []
        cutoff = datetime.now(timezone.utc) - timedelta(
            minutes=self._config.min_age_minutes
        )
        stamped = []
        paginator = self._s3.get_paginator("list_objects_v2")
        # Firehose writes transform and Splunk delivery failures under
        # different prefixes, so every one has to be scanned. Keys are
        # date-prefixed, so listing order is roughly chronological; capping
        # each listing keeps a huge backlog from eating the runtime.
        for prefix in self._config.failed_prefixes:
            pages = paginator.paginate(
                Bucket=self._config.bucket,
                Prefix=prefix,
                PaginationConfig={"MaxItems": max(limit * 20, 1000)},
            )
            for page in pages:
                for obj in page.get("Contents", []):
                    if obj["LastModified"] <= cutoff:
                        stamped.append((obj["LastModified"], obj["Key"]))
        stamped.sort()
        return [key for _, key in stamped[:limit]]

    def read_manifest(self, key: str) -> list[tuple[str, bytes]]:
        """Return (error_code, raw_payload) per line of a Firehose error manifest."""
        body = self._s3.get_object(Bucket=self._config.bucket, Key=key)["Body"].read()
        if body[:2] == GZIP_MAGIC:
            body = gzip.decompress(body)
        records = []
        for line in body.splitlines():
            if not line.strip():
                continue
            document = json.loads(line)
            records.append((
                document.get("errorCode", ""),
                base64.b64decode(document["rawData"]),
            ))
        return records

    def move(self, key: str, dest_prefix: str) -> None:
        """Relocate an object under another prefix (copy first, then delete)."""
        self._s3.copy_object(
            Bucket=self._config.bucket,
            CopySource={"Bucket": self._config.bucket, "Key": key},
            Key=f"{dest_prefix}{key}",
        )
        self._s3.delete_object(Bucket=self._config.bucket, Key=key)


class FirehoseReingester:
    """Re-ingest raw CloudWatch envelopes into the delivery stream."""

    def __init__(self, stream: str, firehose_client) -> None:
        self._stream = stream
        self._firehose = firehose_client

    def send(self, payloads: list[bytes]) -> None:
        """Put payloads back into Firehose in count- and size-bounded batches."""
        batch: list[bytes] = []
        size = 0
        for payload in payloads:
            over_count = len(batch) == FIREHOSE_BATCH_RECORDS
            over_size = size + len(payload) > FIREHOSE_BATCH_BYTES
            if batch and (over_count or over_size):
                self._put_batch(batch)
                batch, size = [], 0
            batch.append(payload)
            size += len(payload)
        if batch:
            self._put_batch(batch)

    def _put_batch(self, batch: list[bytes]) -> None:
        response = self._firehose.put_record_batch(
            DeliveryStreamName=self._stream,
            Records=[{"Data": payload} for payload in batch],
        )
        failed = response.get("FailedPutCount", 0)
        if failed:
            raise RuntimeError(
                f"{failed}/{len(batch)} records rejected by {self._stream}"
            )


class ObjectReplayer:
    """Replay one failed object, all records or none."""

    def __init__(self, config: ReplayConfig, store: FailedObjectStore,
                 reingester: FirehoseReingester) -> None:
        self._config = config
        self._store = store
        self._reingester = reingester

    def replay(self, key: str) -> str:
        """Replay one object; return 'replayed' or 'quarantined'."""
        envelopes = []
        for code, payload in self._store.read_manifest(key):
            envelope = self._envelope(payload)
            reason = self._blocker(code, envelope)
            # Decide before sending anything: a partial send followed by a
            # move to quarantine would double-deliver those records when a
            # human retries the object by hand.
            if reason:
                logger.error("quarantining %s: %s", key, reason)
                self._store.move(key, self._config.quarantine_prefix)
                return "quarantined"
            envelopes.append(envelope)

        self._reingester.send([self._repack(envelope) for envelope in envelopes])
        self._store.move(key, self._config.replayed_prefix)
        return "replayed"

    def _blocker(self, code: str, envelope: dict | None) -> str:
        if code in self._config.permanent_error_codes:
            return f"errorCode {code} is permanent"
        # Only a gzipped CloudWatch envelope survives the transform. Anything
        # else comes straight back to the failure prefix on the next pass.
        if envelope is None:
            return f"errorCode {code or 'none'}, payload is not a CloudWatch envelope"
        attempts = int(envelope.get(REPLAY_ATTEMPT_KEY, 0))
        if attempts >= self._config.max_replay_attempts:
            return f"already replayed {attempts} time(s) and failed again"
        return ""

    @staticmethod
    def _envelope(payload: bytes) -> dict | None:
        if payload[:2] != GZIP_MAGIC:
            return None
        try:
            envelope = json.loads(gzip.decompress(payload))
        except (EOFError, OSError, ValueError):
            return None
        return envelope if isinstance(envelope, dict) else None

    @staticmethod
    def _repack(envelope: dict) -> bytes:
        marked = {
            **envelope,
            REPLAY_ATTEMPT_KEY: int(envelope.get(REPLAY_ATTEMPT_KEY, 0)) + 1,
        }
        # Compact separators keep the re-serialised envelope no larger than
        # the original, so it stays under Firehose's per-record limit.
        return gzip.compress(json.dumps(marked, separators=(",", ":")).encode())

CONFIG = ReplayConfig.from_env()
SESSION = boto3.Session()
# Built once per container: constructing clients rebuilds botocore metadata
# and the TLS pool, which is wasted work on every scheduled run.
S3_CLIENT = SESSION.client("s3")
FIREHOSE_CLIENT = SESSION.client("firehose")


def handler(event: dict, context: object) -> dict:
    """Scheduled entry point: replay aged failed objects, oldest first."""
    store = FailedObjectStore(CONFIG, S3_CLIENT)
    replayer = ObjectReplayer(
        CONFIG,
        store,
        FirehoseReingester(CONFIG.delivery_stream, FIREHOSE_CLIENT),
    )

    counts = {"replayed": 0, "quarantined": 0, "failed": 0}
    for key in store.eligible_keys(CONFIG.max_objects):
        if context.get_remaining_time_in_millis() < TIME_GUARD_MS:
            logger.warning("approaching timeout, stopping before %s", key)
            break
        try:
            counts[replayer.replay(key)] += 1
        except (ClientError, RuntimeError, ValueError, KeyError, OSError) as exc:
            counts["failed"] += 1
            logger.error("replay failed for %s (will retry): %s", key, exc)

    logger.info("replayed=%d quarantined=%d failed=%d",
                counts["replayed"], counts["quarantined"], counts["failed"])
    return counts
