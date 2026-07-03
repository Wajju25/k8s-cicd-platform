"""Orders API application entry point.

Exposes liveness and readiness probes for Kubernetes plus a minimal orders
resource backed by an in-memory store. Build metadata (version and git SHA)
is injected through environment variables at image build time.
"""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status

from orders_api import __version__
from orders_api.models import HealthStatus, Order, OrderCreate, VersionInfo
from orders_api.store import OrderNotFoundError, OrderStore

logger = logging.getLogger("orders_api")

APP_NAME = "orders-api"
APP_VERSION = os.getenv("APP_VERSION", __version__)
GIT_SHA = os.getenv("GIT_SHA", "unknown")

store = OrderStore()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Flip the readiness flag once startup work completes."""
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logger.info("starting %s version=%s git_sha=%s", APP_NAME, APP_VERSION, GIT_SHA)
    application.state.ready = True
    yield
    application.state.ready = False
    logger.info("shutting down %s", APP_NAME)


app = FastAPI(
    title="Orders API",
    description="Sample microservice used by the k8s-cicd-platform reference pipelines.",
    version=APP_VERSION,
    lifespan=lifespan,
)


@app.get("/healthz", response_model=HealthStatus, tags=["probes"])
async def healthz() -> HealthStatus:
    """Liveness probe. Returns 200 while the process can serve traffic."""
    return HealthStatus(status="ok")


@app.get("/readyz", response_model=HealthStatus, tags=["probes"])
async def readyz() -> HealthStatus:
    """Readiness probe. Returns 503 until startup completes."""
    if not getattr(app.state, "ready", False):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="service is not ready",
        )
    return HealthStatus(status="ready")


@app.get("/version", response_model=VersionInfo, tags=["meta"])
async def version() -> VersionInfo:
    """Report the build version and git SHA baked into the running image."""
    return VersionInfo(name=APP_NAME, version=APP_VERSION, git_sha=GIT_SHA)


@app.get("/api/v1/orders", response_model=list[Order], tags=["orders"])
async def list_orders() -> list[Order]:
    """Return every order currently held in the store."""
    return store.list()


@app.post(
    "/api/v1/orders",
    response_model=Order,
    status_code=status.HTTP_201_CREATED,
    tags=["orders"],
)
async def create_order(payload: OrderCreate) -> Order:
    """Create an order and return it with its generated id."""
    order = store.create(payload)
    logger.info("created order id=%s customer=%s", order.id, order.customer)
    return order


@app.get("/api/v1/orders/{order_id}", response_model=Order, tags=["orders"])
async def get_order(order_id: str) -> Order:
    """Fetch a single order by id."""
    try:
        return store.get(order_id)
    except OrderNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"order {order_id} not found",
        ) from exc


@app.delete(
    "/api/v1/orders/{order_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    tags=["orders"],
)
async def delete_order(order_id: str) -> None:
    """Delete an order by id."""
    try:
        store.delete(order_id)
    except OrderNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"order {order_id} not found",
        ) from exc
