# Slim image — no Chromium needed (Outstand + Higgsfield are HTTP APIs).
FROM python:3.12-slim-bookworm

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY core/ core/
COPY platforms/ platforms/
COPY main.py .

RUN mkdir -p data assets logs

CMD ["python", "main.py", "run"]
