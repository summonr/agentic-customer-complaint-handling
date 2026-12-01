from typing import TypedDict


class TriageState(TypedDict, total=False):
    rfc_message_id: str
    message_id: str
    attachment: dict | None
    problem: str
    routing_reason: str
    action: str
    observation: str
    note: str | None
    team: str
    forwarded_id: str
