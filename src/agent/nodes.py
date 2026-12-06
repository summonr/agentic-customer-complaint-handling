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
    observation = tools.inspect_attachment(state["message_id"], state["attachment"])
    # Determine success based on actual parsing result
    attachment_handled = "No readable time series" not in observation and "failed" not in observation.lower()
    return {
        "observation": observation,
        "attachment_handled": attachment_handled
    }


def forward(state: TriageState) -> TriageState:
    team, forwarded_id = mailpit.forward(
        state["message_id"], state["action"],
        summary={
            "Problem": state["problem"],
            "Attachment": "Yes" if state.get("attachment") else "No",
            "Routing reason": state["routing_reason"],
        },
    )

    result = {"team": team, "forwarded_id": forwarded_id}
    # Pass through attachment_handled if it was determined during inspection
    if "attachment_handled" in state:
        result["attachment_handled"] = state["attachment_handled"]

    return result
