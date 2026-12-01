import logging
import os
from typing import Any

import httpx
from pydantic import BaseModel

logger = logging.getLogger(__name__)

DEFAULT_OPENTSLM_TIMEOUT = 60.0


class OpenTSLMTimeout(Exception):
    """OpenTSLM accepted the request but did not answer within the time budget."""

    def __init__(self, budget: float):
        super().__init__(f"OpenTSLM did not answer within {budget:g} s")
        self.budget = budget


class EvidenceLocation(BaseModel):
    """Specific location in time series where behavior was found."""

    location: str  # e.g., "sample 7-9"
    values: list[float]  # Raw values at this location
    magnitude: str  # e.g., "+16/-18 bpm"
    duration: str  # How long the pattern lasted


class BehaviorLocalizationResult(BaseModel):
    """Result of searching time series for described behavior."""

    complaint_behavior: str  # What customer described
    behavior_found: bool
    evidence: list[EvidenceLocation]  # Empty if behavior_found=False
    summary: str  # Concise description of findings


def analyze_behavior_in_timeseries(
    complaint_text: str, timeseries_data: dict[str, Any]
) -> BehaviorLocalizationResult | None:
    """
    Locate described behavior in time series data via OpenTSLM.

    Searches for evidence of what customer describes. Returns specific findings
    (locations, magnitudes, durations) or None if OpenTSLM unavailable.

    The worker handles one email at a time and this runs before classification, so the call
    gets a limited budget (OPENTSLM_TIMEOUT seconds). When it expires, OpenTSLMTimeout is raised so
    the caller can tell the team; routing continues on text alone. Other failures return None.
    """
    if not os.getenv("OPENTSLM_URL"):
        logger.debug("OpenTSLM not configured, skipping behavior analysis")
        return None

    try:
        budget = float(os.getenv("OPENTSLM_TIMEOUT", DEFAULT_OPENTSLM_TIMEOUT))
        response = httpx.post(
            f"{os.environ['OPENTSLM_URL'].rstrip('/')}/api/analyze",
            json={
                "task": "locate_behavior",
                "complaint": complaint_text,
                "time_series": {
                    "label": timeseries_data.get("label"),
                    "values": timeseries_data.get("values"),
                    "metadata": timeseries_data.get("metadata"),
                },
                "format": BehaviorLocalizationResult.model_json_schema(),
                "options": {"temperature": 0, "stream": False},
            },
            # A service that is down fails at connect, so that phase gets a fixed short limit.
            timeout=httpx.Timeout(budget, connect=min(budget, 2.0)),
        )
        response.raise_for_status()
        return BehaviorLocalizationResult.model_validate_json(
            response.json()["message"]["content"]
        )
    except httpx.ReadTimeout as e:
        logger.warning("OpenTSLM did not answer within %g s.", budget)
        raise OpenTSLMTimeout(budget) from e
    except Exception as e:
        logger.warning(f"OpenTSLM analysis failed: {e}")
        return None
