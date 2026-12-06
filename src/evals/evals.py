"""Evaluate email routing accuracy against labeled test cases in data.json.

Each entry in data.json pairs an email with the team it should route to.
Qwen sees only the subject and body and picks a team. A match with the
expected team counts as a pass. Results are logged to MLflow with per-team
breakdown and a link to inspect individual predictions.
"""

import json
import os
from collections import Counter
from pathlib import Path

import mlflow
from mlflow.genai.scorers import scorer

from agent.model import decide


def load_cases() -> list[dict]:
    with Path(__file__).with_name("data.json").open(encoding="utf-8") as source:
        return json.load(source)


def predict_case(case: dict) -> dict:
    mailbox = decide(**case["inputs"]).action
    return {**case, "outputs": mailbox}


def passed(scores: list[float]) -> int:
    return scores.count(1)


def failed(scores: list[float]) -> int:
    return scores.count(0)


@scorer(aggregations=[passed, failed])
def correct_mailbox(outputs: str, expectations: dict) -> bool:
    return outputs == expectations["team"]


def print_results(result, predictions, experiment_id):
    print(f"\n{'='*60}")
    print(f"Routing Evaluation Results")
    print(f"{'='*60}")
    print(f"Passed: {result.metrics['correct_mailbox/passed']:.0f}")
    print(f"Failed: {result.metrics['correct_mailbox/failed']:.0f}")

    total = len(predictions)
    passed_count = result.metrics['correct_mailbox/passed']
    accuracy = passed_count / total * 100
    print(f"Accuracy: {accuracy:.1f}% ({passed_count:.0f}/{total})")

    # Per-team accuracy
    team_stats = Counter()
    team_correct = Counter()
    for pred in predictions:
        team = pred["expectations"]["team"]
        team_stats[team] += 1
        if pred["outputs"] == team:
            team_correct[team] += 1

    print(f"\nPer-team accuracy:")
    for team in sorted(team_stats.keys()):
        team_acc = team_correct[team] / team_stats[team] * 100
        print(f"  {team:12} {team_correct[team]:2}/{team_stats[team]:2} ({team_acc:5.1f}%)")

    page = f"http://127.0.0.1:5000/#/experiments/{experiment_id}/evaluation-runs"
    print(f"\nInspect predictions: {page}/{result.run_id}/details")
    print(f"{'='*60}\n")


def main() -> None:
    predictions = [predict_case(case) for case in load_cases()]
    experiment = mlflow.set_experiment("email-triage-routing")
    result = mlflow.genai.evaluate(data=predictions, scorers=[correct_mailbox])

    with mlflow.start_run():
        mlflow.log_params({
            "test_cases": len(predictions),
            "model": os.environ.get("OLLAMA_MODEL", "unknown")
        })

    print_results(result, predictions, experiment.experiment_id)


if __name__ == "__main__":
    main()
