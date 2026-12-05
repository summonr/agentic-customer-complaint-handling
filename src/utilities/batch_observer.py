"""Observe LangGraph node starts without coupling nodes to the admin UI."""

import logging
import os

import mlflow
from langchain_core.callbacks import BaseCallbackHandler

from utilities import batch_status, tspulse

logger = logging.getLogger(__name__)
STEPS = {"detection": "Reading Central", "decide": "Qwen deciding",
         "inspect_attachment": "Inspecting attachment", "forward": "Forwarding"}


class BatchObserver(BaseCallbackHandler):
    def __init__(self, message_id):
        self.message_id = message_id

    def record(self, status, **details):
        try:
            batch_status.update(self.message_id, status, **details)
        except Exception:
            logger.exception("Could not record batch status")

    def on_chain_start(self, serialized, inputs, *, name=None, **kwargs):
        if name in STEPS:
            self.record(STEPS[name])

    def tool_activity(self, observation):
        try:
            batch_status.record_tool_call(self.message_id, observation)
        except Exception:
            logger.exception("Could not record TSPulse activity")


def invoke_with_progress(invoke, state, experiment_id):
    config = {"run_name": "mail_triage"}
    if not os.getenv("BATCH_STATUS_DB") or not state.get("rfc_message_id"):
        return invoke(state, config=config)

    observer = BatchObserver(state["rfc_message_id"])
    token = tspulse.on_request.set(observer.tool_activity)
    try:
        result = invoke(state, config={**config, "callbacks": [observer]})
    except Exception:
        observer.record("Routing failed")
        raise
    finally:
        tspulse.on_request.reset(token)
    if result.get("forwarded_id"):
        observer.record("Delivered", result=result, trace=mlflow.get_last_active_trace_id(),
                        experiment=experiment_id)
    return result
