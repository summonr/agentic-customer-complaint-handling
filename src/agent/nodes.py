from agent import model, tools
from agent.state import TriageState
from utilities import mailpit


def detection(state: TriageState) -> TriageState:
    message_id = state.get("message_id") or mailpit.detect_email(state.get("rfc_message_id"))
    if not message_id:
        return {}
    return {"message_id": message_id, "attachment": mailpit.read_attachment_info(message_id)}


def decide(state: TriageState) -> TriageState:
    subject, body = mailpit.read_complaint(state["message_id"])
    attachment = state.get("attachment") or {}
    decision = model.decide(subject, body, attachment.get("filename", ""), state.get("observation", ""))
    return {"action": decision.action, "problem": decision.problem, "routing_reason": decision.routing_reason}


def inspect_attachment(state: TriageState) -> TriageState:
    observation, note = tools.inspect_attachment(state["message_id"], state["attachment"])
    return {"observation": observation, "note": note}


def forward(state: TriageState) -> TriageState:
    team, forwarded_id = mailpit.forward(
        state["message_id"], state["action"], note=state.get("note"),
        summary={
            "Problem": state["problem"],
            "Attachment": "Yes" if state.get("attachment") else "No",
            "Routing reason": state["routing_reason"],
        },
    )
    return {"team": team, "forwarded_id": forwarded_id}
