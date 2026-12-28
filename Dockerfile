FROM node:22-bookworm-slim AS web
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1
COPY frontend/package*.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/tsconfig.json frontend/next.config.mjs ./
COPY frontend/app ./app
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 SIGNAL_DB=/data/audits.db
WORKDIR /srv
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 -m signal && mkdir /data && chown signal:signal /data
COPY backend/app backend/app
COPY data/snapshots.json data/snapshots.json
COPY --from=web /web/out frontend/out
USER signal
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT')+'/api/health', timeout=3)"
CMD ["sh","-c","exec uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port \"$PORT\" --workers 1 --no-access-log"]
