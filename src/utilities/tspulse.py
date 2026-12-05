"""Fetch an anomaly observation from the local TSPulse service."""

import logging
import os
from collections.abc import Callable
from contextvars import ContextVar

import httpx

logger = logging.getLogger(__name__)
# Per-invocation hook. Standalone tool calls don't require a simulator or database.
on_request: ContextVar[Callable[[str | None], None] | None] = ContextVar("tspulse_request", default=None)


def inspect_series(values: list[float]) -> str:
    if not 1536 <= len(values) <= 16384:
        return "Anomaly scoring skipped. The local service accepts 1,536 to 16,384 readings."
    url = os.getenv("TSPULSE_URL", "http://localhost:8080").rstrip("/")
    notify = on_request.get()
    if notify:
        notify(None)
    try:
        response = httpx.post(f"{url}/api/analyze", json={"values": values}, timeout=60)
        response.raise_for_status()
        peak = response.json()
        observation = (f"TSPulse ranked sample {peak['sample']} highest for unusual behavior "
                       f"(value {peak['value']:g}, anomaly score {peak['score']:.3f}).")
    except httpx.TimeoutException:
        observation = "TSPulse timed out. Review the readings manually."
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        logger.exception("TSPulse analysis unavailable")
        observation = "TSPulse was unavailable. Review the readings manually."
    if notify:
        notify(observation)
    return observation
