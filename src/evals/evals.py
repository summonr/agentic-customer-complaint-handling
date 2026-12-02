"""Check Qwen's mailbox choices against the labeled emails in data.json."""

# Each entry in data.json pairs an email with the mailbox it should go to.
# For example, the duplicate-charge email belongs in Billing. Qwen sees only
# the subject and body and picks a mailbox. A match with the expected mailbox
# counts as a pass. The script prints how many passed and failed, plus a link
# to inspect individual predictions in MLflow.

import json
from pathlib import Path

import mlflow
from mlflow.genai.scorers import scorer

from agent.model import decide


def load_cases() -> list[dict]:
    with Path(__file__).with_name("data.json").open(encoding="utf-8") as source:
        return json.load(source)


def predict_case(case: dict) -> dict:
    # This uses the live agent's routing function, which calls Qwen through local Ollama.
    # Only the email in "inputs" goes to the model. We save its choice as "outputs"
    # alongside the ground truth in "expectations" so MLflow can score the pair.
    mailbox = decide(**case["inputs"]).action
    return {**case, "outputs": mailbox}


# MLflow gives the counting functions one score per graded email: 1 for True, 0 for False.
def passed(scores: list[float]) -> int:
    return scores.count(1)


def failed(scores: list[float]) -> int:
    return scores.count(0)


# Grade each email by exact mailbox match, then save both counts for the run.
@scorer(aggregations=[passed, failed])
def correct_mailbox(outputs: str, expectations: dict) -> bool:
    return outputs == expectations["team"]


def print_results(result, experiment_id):
    print(f"Passed (True): {result.metrics['correct_mailbox/passed']:.0f}")
    print(f"Failed (False): {result.metrics['correct_mailbox/failed']:.0f}")
    page = f"http://127.0.0.1:5000/#/experiments/{experiment_id}/evaluation-runs"
    print(f"Open in your browser: {page}/{result.run_id}/details")


def main() -> None:
    predictions = [predict_case(case) for case in load_cases()]
    # An experiment groups related runs in the MLflow UI. Each evaluate() call below
    # records a run with the predictions and scores. Use the same data.json after a
    # prompt or model change to compare how the two versions handled the same emails.
    experiment = mlflow.set_experiment("email-triage-routing")
    result = mlflow.genai.evaluate(data=predictions, scorers=[correct_mailbox])
    print_results(result, experiment.experiment_id)


if __name__ == "__main__":
    main()
