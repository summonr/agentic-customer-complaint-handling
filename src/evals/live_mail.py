"""Send an isolated synthetic message through the running worker."""

from dataclasses import dataclass
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default
from email.utils import formatdate, make_msgid
from pathlib import Path
from time import monotonic

from utilities import mailpit
from utilities.samples import submit_to_central


@dataclass
class Delivery:
    mailbox: str
    message_id: str
    mailpit_id: str
    handoff_seconds: float
    summary: str
    original: str
    attachments: dict[str, bytes | None]

    def evidence(self) -> dict:
        return {
            "mailbox": self.mailbox,
            "message_id": self.message_id,
            "mailpit_id": self.mailpit_id,
            "handoff_seconds": self.handoff_seconds,
            "summary": self.summary,
            "attachment_names": list(self.attachments),
        }


def deliver(subject: str, body: str, attachment: tuple[str, bytes] | None = None) -> Delivery:
    message = EmailMessage()
    message["From"] = "Evaluation <eval@demo.test>"
    message["To"] = mailpit.ADDRESSES["central"]
    message["Subject"] = subject
    message["Date"] = formatdate()
    message_id = make_msgid(domain="demo.test")
    message["Message-ID"] = message_id
    message.set_content(body)
    if attachment:
        filename, data = attachment
        message.add_attachment(data, maintype="application", subtype="octet-stream", filename=filename)

    submit_to_central(message)
    mailpit.wait_for_message("central", message_id)
    arrived = monotonic()
    mailbox, delivered = mailpit.wait_for_routing(message_id, timeout=330)
    elapsed = monotonic() - arrived
    return read_delivery(mailbox, delivered["ID"], message_id, elapsed)


def read_delivery(mailbox: str, mailpit_id: str, message_id: str, elapsed: float) -> Delivery:
    raw = mailpit.request(mailbox, "GET", f"{mailpit.message_path(mailpit_id)}/raw").content
    forwarded = BytesParser(policy=default).parsebytes(raw)
    plain = forwarded.get_body(preferencelist=("plain",))
    summary, _, original = (plain.get_content() if plain else "").partition("Original email:")
    return Delivery(
        mailbox, message_id, mailpit_id, elapsed, summary, original,
        {part.get_filename(): part.get_payload(decode=True) for part in forwarded.iter_attachments()},
    )


def case_attachment(case: dict) -> tuple[str, bytes] | None:
    attachment = case.get("attachment")
    if attachment is None:
        return None
    if "path" in attachment:
        root = Path(__file__).resolve().parents[2]
        data = (root / attachment["path"]).read_bytes()
    else:
        data = attachment["text"].encode()
    return attachment["filename"], data


def deliver_case(case: dict) -> Delivery:
    return deliver(case["subject"], case["body"], case_attachment(case))
