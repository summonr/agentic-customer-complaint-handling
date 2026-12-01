from threading import Lock

import pandas as pd
import torch
from fastapi import FastAPI
from pydantic import BaseModel, Field, FiniteFloat
from tsfm_public.models.tspulse import TSPulseForReconstruction
from tsfm_public.toolkit.ad_helpers import AnomalyScoreMethods
from tsfm_public.toolkit.time_series_anomaly_detection_pipeline import TimeSeriesAnomalyDetectionPipeline

app = FastAPI()
torch.set_num_threads(2)
# The IBM pipeline keeps per-request state while scoring.
inference_lock = Lock()
model = TSPulseForReconstruction.from_pretrained("/model", num_input_channels=1, mask_type="user")
pipeline = TimeSeriesAnomalyDetectionPipeline(
    model.eval(), timestamp_column="position", target_columns=["value"],
    prediction_mode=[AnomalyScoreMethods.TIME_RECONSTRUCTION.value],
    aggregation_length=8, smoothing_length=3, aggr_function="max", device=-1,
)


class Series(BaseModel):
    values: list[FiniteFloat] = Field(min_length=1536, max_length=16384)


@app.get("/ready")
def ready():
    return {"ready": True}


@app.post("/api/analyze")
def analyze(series: Series):
    # IBM's pipeline expects a regular time axis. Report positions, never inferred wall-clock times.
    frame = pd.DataFrame({"value": series.values,
                          "position": pd.date_range("2000", periods=len(series.values), freq="s")})
    with inference_lock, torch.inference_mode():
        scored = pipeline(frame, batch_size=32, predictive_score_smoothing=False)
    scores = scored["anomaly_score"]
    peak = int(scores.to_numpy().argmax())
    return {"sample": peak + 1, "value": series.values[peak], "score": float(scores.iloc[peak])}
