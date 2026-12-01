import logging

from utilities.timeseries import detect_and_parse_timeseries, select_series
from utilities import mailpit, tspulse

logger = logging.getLogger(__name__)


def inspect_attachment(message_id: str, attachment: dict) -> str:
    """Return the attachment evidence for Qwen’s final decision."""
    try:
        data = mailpit.get_attachment_data(message_id, attachment["part_id"])
        parsed = detect_and_parse_timeseries(attachment["filename"], data)
        series = select_series(parsed) if parsed else None
        if not series:
            return "No readable time series in the attachment."
        summary = f"Numeric series {series['label']} with {series['metadata']['count']} samples."
        return f"{summary} {tspulse.inspect_series(series['values'])}"
    except Exception:
        logger.exception("Could not inspect the attachment of %s", message_id)
        return "Attachment inspection failed."
