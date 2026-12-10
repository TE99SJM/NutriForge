# syntax=docker/dockerfile:1
# ---- stage 1: build the web interface ----------------------------------------------------
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- stage 2: Python runtime -------------------------------------------------------------
FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    NUTRIFORGE_DATA_DIR=/data \
    NUTRIFORGE_STATIC_DIR=/app/static
WORKDIR /app
COPY backend/pyproject.toml ./backend/
COPY backend/nutriforge ./backend/nutriforge
RUN pip install ./backend && rm -rf /root/.cache
COPY --from=web /web/dist ./static
RUN useradd --system --uid 1000 --home-dir /app nutriforge && mkdir -p /data && chown nutriforge /data
USER nutriforge
VOLUME ["/data"]
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8090/api/health', timeout=4).status == 200 else 1)"
CMD ["nutriforge", "serve", "--host", "0.0.0.0", "--port", "8090"]
