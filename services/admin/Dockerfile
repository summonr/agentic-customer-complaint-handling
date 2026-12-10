FROM python:3.12-slim
RUN pip install --no-cache-dir fastapi==0.121.3 uvicorn==0.38.0 httpx==0.28.1
WORKDIR /workspace
ENV PYTHONPATH=/workspace/src
COPY app.py evaluation.py fixtures.py index.html ./
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8501"]
