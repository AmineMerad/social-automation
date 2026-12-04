# Ledgerwise AI sales platform — production image.
# Stage 1 builds the React dashboard; stage 2 serves API + dashboard from FastAPI.
FROM node:20-alpine AS dashboard
WORKDIR /ui
COPY dashboard/package.json dashboard/package-lock.json ./
RUN npm ci
COPY dashboard/ .
RUN npm run build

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
COPY agents/ agents/
COPY api/ api/
COPY integrations/ integrations/
COPY orchestration/ orchestration/
COPY evals/ evals/
COPY main.py .
COPY --from=dashboard /ui/dist dashboard/dist/

RUN mkdir -p data assets logs

EXPOSE 8000
CMD ["sh", "-c", "uvicorn api.app:app --host 0.0.0.0 --port ${PORT:-8000}"]
