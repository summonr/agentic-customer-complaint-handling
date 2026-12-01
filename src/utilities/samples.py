import os
import smtplib
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import SMTP
from email.utils import formatdate, make_msgid
from pathlib import Path

from utilities.mailpit import ADDRESSES

SAMPLES = {
    "help": Path("sample_emails/help-request.eml"),
    "attachment": Path("sample_emails/help-request-with-attachment.eml"),
    "health": Path("sample_emails/health-monitor-complaint.eml"),
}


def submit_to_central(message: EmailMessage) -> None:
    host = os.getenv("MAILPIT_SMTP_HOST", "mailpit")
    port = int(os.getenv("MAILPIT_SMTP_PORT", "1025"))
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        smtp.send_message(message, to_addrs=[ADDRESSES["central"]])


def prepare_sample(sample: Path) -> EmailMessage:
    message = BytesParser(policy=SMTP).parsebytes(sample.read_bytes())
    rfc_message_id = make_msgid(domain="demo.test")
    message["Date"] = formatdate()
    message["Message-ID"] = rfc_message_id
    return message


def send_sample(sample: Path) -> str:
    message = prepare_sample(sample)
    submit_to_central(message)
    return str(message["Message-ID"])
