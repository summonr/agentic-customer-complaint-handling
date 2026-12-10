import json
from pathlib import Path

CASE_DIR = Path(__file__).parent


def load_cases(tc_id: str) -> list[dict]:
    cases = json.loads((CASE_DIR / f"{tc_id.lower()}.json").read_text(encoding="utf-8"))
    case_ids = [case["id"] for case in cases]
    if not case_ids or len(case_ids) != len(set(case_ids)):
        raise ValueError(f"{tc_id} needs at least one case and unique case IDs.")
    return cases
