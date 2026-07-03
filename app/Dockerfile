# syntax=docker/dockerfile:1.7
#
# Multi-stage build for the Orders API.
# Build context is the repository root:
#   docker build -f app/Dockerfile -t orders-api:local .

# --- Stage 1: build dependencies into an isolated prefix -------------------
FROM python:3.12-slim AS builder

WORKDIR /build

COPY app/requirements.txt .

RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# --- Stage 2: minimal runtime image ----------------------------------------
FROM python:3.12-slim AS runtime

ARG APP_VERSION=0.1.0
ARG GIT_SHA=unknown

LABEL org.opencontainers.image.title="orders-api" \
      org.opencontainers.image.description="Sample FastAPI microservice for the k8s-cicd-platform reference pipelines" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_VERSION=${APP_VERSION} \
    GIT_SHA=${GIT_SHA}

# Run as a dedicated non-root user; uid/gid match the pod securityContext.
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --shell /usr/sbin/nologin --no-create-home app

WORKDIR /srv/app

COPY --from=builder /install /usr/local
COPY app/orders_api ./orders_api

USER 10001:10001

EXPOSE 8000

# Docker-level healthcheck for local runs and plain-Docker hosts.
# Kubernetes uses the /healthz and /readyz probes defined in the Helm chart.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).status == 200 else 1)"]

CMD ["uvicorn", "orders_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
