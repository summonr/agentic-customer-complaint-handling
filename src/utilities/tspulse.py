"""Fetch an anomaly observation from the local TSPulse service."""

import logging
import os

import httpx

logger = logging.getLogger(__name__)


def inspect_series(values: list[float]) -> str:
    if not 1536 <= len(values) <= 16384:
        return "Anomaly scoring skipped. The local service accepts 1,536 to 16,384 readings."
    url = os.getenv("TSPULSE_URL", "http://localhost:8080").rstrip("/")
    try:
        response = httpx.post(f"{url}/api/analyze", json={"values": values}, timeout=60)
        response.raise_for_status()
        peak = response.json()
        return (f"TSPulse ranked sample {peak['sample']} highest for unusual behavior "
                f"(value {peak['value']:g}, anomaly score {peak['score']:.3f}).")
    except httpx.TimeoutException:
        return "TSPulse timed out. Review the readings manually."
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        logger.exception("TSPulse analysis unavailable")
        return "TSPulse was unavailable. Review the readings manually."
