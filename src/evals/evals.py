"""Evaluate email routing accuracy against labeled test cases in data.json.

Each entry in data.json is a test case with:
- inputs: email data (subject, body, and optional attachment filename)
- expectations: expected TriageState output (team, attachment_handled, etc.)

The evaluation calls the agent's full triage workflow, which handles:
- Email routing decisions
- Attachment detection and analysis (if present)
- TriageState enrichment

Attachment cases are tested with mocked Mailpit functions that provide sample files.
Results are compared against expectations and logged to MLflow.
"""

import json
import os
import uuid
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import mlflow
from mlflow.genai.scorers import scorer

from agent.graph import run_triage
from utilities import mailpit


def load_cases() -> list[dict]:
    data_file = Path(__file__).parent / "test_data" / "data.json"
    with data_file.open(encoding="utf-8") as source:
        return json.load(source)


def predict_case(case: dict) -> dict:
    """Run the agent's full triage workflow on the email and return results."""
    inputs = case["inputs"]
    attachment_filename = inputs.get("attachment")
    subject = inputs.get("subject", "")
    body = inputs.get("body", "")

    mock_message_id = uuid.uuid4().hex

    def mock_detect_email(rfc_message_id: str = None) -> str:
        """Return mock message ID without looking in Mailpit."""
        return mock_message_id

    def mock_read_complaint(message_id: str) -> tuple[str, str]:
        """Return subject and body from test case."""
        return subject, body

    def mock_read_attachment_info(message_id: str) -> dict | None:
        """Return attachment info if attachment present."""
        if not attachment_filename:
            return None

        test_data_dir = Path(__file__).parent / "test_data"
        attachment_path = test_data_dir / attachment_filename

        if not attachment_path.exists():
            raise FileNotFoundError(f"Sample attachment not found: {attachment_path}")

        attachment_data = attachment_path.read_bytes()
        return {
            "part_id": "1.2",
            "filename": attachment_filename,
            "size": len(attachment_data),
            "mime_type": "text/plain" if attachment_filename.endswith(".csv") else "application/json"
        }

    def mock_get_attachment_data(message_id: str, part_id: str) -> bytes:
        """Return attachment data from sample files."""
        test_data_dir = Path(__file__).parent / "test_data"
        attachment_path = test_data_dir / attachment_filename
        return attachment_path.read_bytes()

    def mock_forward(message_id: str, mailbox: str = "review", *, summary: dict | None = None) -> tuple[str, str]:
        """Mock email forwarding - return team and mock forwarded ID."""
        return mailbox, uuid.uuid4().hex

    # Mock all necessary mailpit functions for the agent workflow
    state = {
        "subject": subject,
        "body": body,
    }

    result = {}
    try:
        with patch.object(mailpit, "detect_email", side_effect=mock_detect_email):
            with patch.object(mailpit, "read_complaint", side_effect=mock_read_complaint):
                with patch.object(mailpit, "read_attachment_info", side_effect=mock_read_attachment_info):
                    with patch.object(mailpit, "get_attachment_data", side_effect=mock_get_attachment_data):
                        with patch.object(mailpit, "forward", side_effect=mock_forward):
                            result = run_triage(state)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Agent failed for case '{subject[:50]}': {type(e).__name__}: {e}")

    # Return case with actual outputs from agent
    return {
        **case,
        "outputs": {
            "team": result.get("team"),
            "attachment_handled": result.get("attachment_handled")
        }
    }


def team_correct(outputs: dict, expectations: dict) -> bool:
    """Scorer: team routing decision matches expectation."""
    return outputs.get("team") == expectations.get("team")


def attachment_handled(outputs: dict, expectations: dict) -> bool:
    """Scorer: attachment handling status matches expectation (when applicable)."""
    # Only score if expectations include attachment_handled
    if "attachment_handled" not in expectations:
        return True  # Pass cases without attachment expectations
    return outputs.get("attachment_handled") == expectations.get("attachment_handled")


@scorer(name="team_accuracy")
def score_team(outputs: dict, expectations: dict) -> bool:
    return team_correct(outputs, expectations)


@scorer(name="attachment_handling")
def score_attachment(outputs: dict, expectations: dict) -> bool:
    return attachment_handled(outputs, expectations)


def print_results(result, predictions, experiment_id):
    print(f"\n{'='*60}")
    print(f"Evaluation Results")
    print(f"{'='*60}")

    # Overall metrics
    total = len(predictions)
    team_passed = result.metrics.get('team_accuracy', 0)
    attachment_passed = result.metrics.get('attachment_handling', 0)

    print(f"Team routing accuracy: {team_passed:.0f}/{total} ({team_passed/total*100:.1f}%)")
    print(f"Attachment handling: {attachment_passed:.0f}/{total}")

    # Per-team breakdown
    team_stats = Counter()
    team_correct_count = Counter()
    attachment_stats = Counter()
    attachment_correct = Counter()

    for pred in predictions:
        team = pred["expectations"]["team"]
        team_stats[team] += 1
        if pred["outputs"]["team"] == team:
            team_correct_count[team] += 1

        # Track attachment metrics
        if "attachment_handled" in pred["expectations"]:
            attachment_stats[team] += 1
            if pred["outputs"].get("attachment_handled") == pred["expectations"]["attachment_handled"]:
                attachment_correct[team] += 1

    print(f"\nPer-team accuracy:")
    for team in sorted(team_stats.keys()):
        accuracy = team_correct_count[team] / team_stats[team] * 100
        print(f"  {team:12} {team_correct_count[team]:2}/{team_stats[team]:2} ({accuracy:5.1f}%)")

    # Attachment handling summary
    if attachment_stats:
        print(f"\nAttachment handling:")
        for team in sorted(attachment_stats.keys()):
            correct = attachment_correct[team]
            total_team = attachment_stats[team]
            accuracy = correct / total_team * 100 if total_team > 0 else 0
            print(f"  {team:12} {correct:2}/{total_team:2} ({accuracy:5.1f}%)")

    page = f"http://127.0.0.1:5000/#/experiments/{experiment_id}/evaluation-runs"
    print(f"\nInspect predictions: {page}/{result.run_id}/details")
    print(f"{'='*60}\n")


def main() -> None:
    cases = load_cases()
    predictions = [predict_case(case) for case in cases]

    # Separate cases with/without attachments for analysis
    routing_only = [p for p in predictions if "attachment_handled" not in p["expectations"]]
    with_attachments = [p for p in predictions if "attachment_handled" in p["expectations"]]

    experiment = mlflow.set_experiment("email-triage-routing")
    result = mlflow.genai.evaluate(data=predictions, scorers=[score_team, score_attachment])

    with mlflow.start_run():
        mlflow.log_params({
            "test_cases": len(predictions),
            "routing_only_cases": len(routing_only),
            "attachment_cases": len(with_attachments),
            "model": os.environ.get("OLLAMA_MODEL", "unknown")
        })

    print_results(result, predictions, experiment.experiment_id)


if __name__ == "__main__":
    main()
