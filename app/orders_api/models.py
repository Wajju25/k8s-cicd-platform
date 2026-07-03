"""Pydantic models for the Orders API."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class OrderStatus(StrEnum):
    """Lifecycle states for an order."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"


class OrderCreate(BaseModel):
    """Payload accepted when a client creates an order."""

    customer: str = Field(min_length=1, max_length=120, description="Customer name")
    item: str = Field(min_length=1, max_length=120, description="Item SKU or name")
    quantity: int = Field(ge=1, le=1000, description="Number of units ordered")


class Order(OrderCreate):
    """A persisted order, as returned by the API."""

    id: str
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime


class HealthStatus(BaseModel):
    """Response body for the liveness and readiness probes."""

    status: str


class VersionInfo(BaseModel):
    """Build metadata injected at image build time."""

    name: str
    version: str
    git_sha: str
