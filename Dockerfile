FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY api/ ./api/
COPY ingestion/ ./ingestion/
COPY normalization/ ./normalization/
COPY privacy/ ./privacy/
COPY profiling/ ./profiling/
COPY research/ ./research/
COPY safety_tests/report.json ./safety_tests/report.json
COPY --from=ui /ui/dist ./frontend/dist
RUN mkdir -p ingestion/.private && useradd --create-home cohort
USER cohort
EXPOSE 8000
CMD ["sh", "-c", "exec python -m uvicorn api.app:app --host 0.0.0.0 --port \"${PORT:-8000}\" --no-access-log"]
