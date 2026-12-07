"""Run each framework scenario three times and record its checks in MLflow."""

import argparse
import json
from importlib import import_module
from itertools import product
from pathlib import Path
from uuid import uuid4

import mlflow

SCENARIOS = {
    "TC01": "tc01_standard_routing",
    "TC02": "tc02_ambiguous_routing",
    "TC03": "tc03_attachment_anomaly",
    "TC04": "tc04_normal_attachment",
    "TC05": "tc05_unreadable_attachment",
    "TC06": "tc06_sensitive_case",
    "TC07": "tc07_incomplete_email",
    "TC08": "tc08_end_to_end",
}

REPETITIONS = 3
CASE_DIR = Path(__file__).with_name("scenarios")


def load_cases(tc_id: str) -> list[dict]:
    cases = json.loads((CASE_DIR / f"{tc_id.lower()}.json").read_text(encoding="utf-8"))
    case_ids = [case["id"] for case in cases]
    if not case_ids or len(case_ids) != len(set(case_ids)):
        raise ValueError(f"{tc_id} needs at least one case and unique case IDs.")
    return cases


def record_case(check_case, case: dict) -> tuple[bool, str]:
    """Run the scenario checks and record the result in the active MLflow run."""
    try:
        checks, evidence = check_case(case)
    except Exception as error:
        checks, evidence = {}, {"error": f"{type(error).__name__}: {error}"}

    passed = bool(checks) and all(checks.values())
    metrics = {name: int(value) for name, value in checks.items()}
    metrics["pass"] = int(passed)
    if "handoff_seconds" in evidence:
        metrics["handoff_seconds"] = evidence["handoff_seconds"]
    mlflow.log_metrics(metrics)
    mlflow.log_dict(
        {"case_id": case["id"], "expected": case["expected"], "checks": checks, "evidence": evidence},
        "outcome.json",
    )
    detail = evidence.get("error") or ", ".join(name for name, value in checks.items() if not value)
    return passed, detail


def select_experiment(name: str) -> None:
    client = mlflow.MlflowClient()
    experiment = client.get_experiment_by_name(name)
    if experiment and experiment.lifecycle_stage == "deleted":
        client.restore_experiment(experiment.experiment_id)
        print(f"Restored MLflow experiment: {name}", flush=True)
    mlflow.set_experiment(name)


def run_scenario(tc_id: str, batch_id: str, revision: str | None) -> None:
    scenario = import_module(f"evals.scenarios.{SCENARIOS[tc_id]}")
    cases = load_cases(tc_id)
    select_experiment(f"{tc_id} - {scenario.TITLE}")
    tags = {"batch_id": batch_id, "tc_id": tc_id}
    if revision:
        tags["git_commit"] = revision

    passed = 0
    for case, repetition in product(cases, range(1, REPETITIONS + 1)):
        case_id = case["id"]
        with mlflow.start_run(
            run_name=f"{tc_id} / {case_id} / repetition {repetition}",
            tags={**tags, "case_id": case_id, "repetition": str(repetition)},
        ) as run:
            success, detail = record_case(scenario.run, case)
            passed += success
            status = "PASS" if success else "FAIL"
            print(f"{run.info.run_name}: {status} ({run.info.run_id}) {detail}".rstrip(), flush=True)
    total = len(cases) * REPETITIONS
    print(f"{tc_id}: {passed}/{total} passed ({passed / total:.0%})", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tc", choices=SCENARIOS, help="Run one scenario instead of all eight.")
    parser.add_argument("--revision", help="Git commit to tag on the framework runs.")
    args = parser.parse_args()

    batch_id = uuid4().hex
    print(f"Evaluation batch: {batch_id}", flush=True)
    selected = [args.tc] if args.tc else SCENARIOS
    for tc_id in selected:
        run_scenario(tc_id, batch_id, args.revision)


if __name__ == "__main__":
    main()
