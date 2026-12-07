"""SES Email Client

Sends HTML email with attachments through SES v2 raw MIME.
"""
import logging
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

LOGGER = logging.getLogger(__name__)


class EmailClient:
    """Send HTML email with attachments through SES v2."""

    def __init__(self, session, sender):
        self._ses = session.client("sesv2")
        self._sender = sender

    def send(self, recipients, subject, html, attachments=None):
        """Send an HTML email; attachments map filename to bytes."""
        msg = MIMEMultipart("mixed")
        msg["Subject"] = subject
        msg["From"] = self._sender
        msg["To"] = ", ".join(recipients)

        body = MIMEMultipart("alternative")
        body.attach(MIMEText(html, "html", "utf-8"))
        msg.attach(body)

        for name, data in (attachments or {}).items():
            part = MIMEApplication(data, Name=name)
            part["Content-Disposition"] = f'attachment; filename="{name}"'
            msg.attach(part)

        resp = self._ses.send_email(
            FromEmailAddress=self._sender,
            Destination={"ToAddresses": list(recipients)},
            Content={"Raw": {"Data": msg.as_bytes()}},
        )
        LOGGER.info("Sent '%s' to %d recipient(s), MessageId=%s", subject, len(recipients), resp["MessageId"])
