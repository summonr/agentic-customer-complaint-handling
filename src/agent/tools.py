import logging

from utilities.timeseries import detect_and_parse_timeseries, normalize_for_opentslm
from utilities import mailpit, opentslm

logger = logging.getLogger(__name__)


def inspect_attachment(message_id: str, attachment: dict) -> tuple[str, str | None]:
    """Return an observation for Qwen and an optional note for the receiving team."""
    try:
        data = mailpit.get_attachment_data(message_id, attachment["part_id"])
        parsed = detect_and_parse_timeseries(attachment["filename"], data)
        series = normalize_for_opentslm(parsed) if parsed else None
        if not series:
            return "No readable time series in the attachment.", None
        summary = f"Numeric series {series['label']} with {series['metadata']['count']} samples."
        subject, body = mailpit.read_complaint(message_id)
        findings = opentslm.analyze_behavior_in_timeseries(f"Subject: {subject}\n\n{body}", series)
        if findings:
            note = format_findings(findings.model_dump())
            return note, note
        return summary, None
    except opentslm.OpenTSLMTimeout as timeout:
        note = format_timeout_note(timeout.budget)
        return note, note
    except Exception:
        logger.exception("Could not inspect the attachment of %s", message_id)
        return "Attachment inspection failed.", None


def format_findings(findings: dict) -> str:
    """Render OpenTSLM findings as a plain-text note for the support team."""
    lines = [
        "Automated time series analysis (OpenTSLM)",
        "",
        f"Described behavior: {findings['complaint_behavior']}",
        f"Found in data: {'yes' if findings['behavior_found'] else 'no'}",
        f"Summary: {findings['summary']}",
    ]
    for evidence in findings.get("evidence") or []:
        lines.append(
            f"- {evidence['location']}: {evidence['magnitude']} over {evidence['duration']} "
            f"(values: {', '.join(str(v) for v in evidence['values'])})"
        )
    return "\n".join(lines) + "\n"


def format_timeout_note(budget: float) -> str:
    """Tell the support team that the attachment analysis did not finish in time."""
    return (
        "Automated time series analysis (OpenTSLM)\n\n"
        f"The analysis did not finish within {budget:g} s, so this attachment was not analysed.\n"
        "Please review the attached data manually.\n"
    )
