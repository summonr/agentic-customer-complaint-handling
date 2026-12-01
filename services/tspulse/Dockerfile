FROM python:3.12-slim
RUN pip install --no-cache-dir torch==2.10.0 --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir granite-tsfm==0.3.12 transformers==4.57.6 fastapi==0.121.3 uvicorn==0.38.0
ARG MODEL_URL=https://huggingface.co/ibm-granite/granite-timeseries-tspulse-r1/resolve/2e64fcdc2a06d3565dfadaf0065c0ab5055f80f2
RUN mkdir /model && python -c "import urllib.request as u; [u.urlretrieve('${MODEL_URL}/'+f,'/model/'+f) for f in ('config.json','model.safetensors','README.md')]"
ENV HF_HUB_OFFLINE=1
WORKDIR /service
COPY server.py .
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
