"""Thread-safe in-memory storage for orders.

The store keeps the service self-contained for pipeline demos. Swapping it
for DynamoDB or RDS only requires replacing this module behind the same
interface.
"""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime

from orders_api.models import Order, OrderCreate


class OrderNotFoundError(KeyError):
    """Raised when an order id does not exist in the store."""


class OrderStore:
    """A minimal thread-safe in-memory repository for orders."""

    def __init__(self) -> None:
        self._orders: dict[str, Order] = {}
        self._lock = threading.Lock()

    def list(self) -> list[Order]:
        with self._lock:
            return list(self._orders.values())

    def create(self, payload: OrderCreate) -> Order:
        order = Order(
            id=uuid.uuid4().hex,
            created_at=datetime.now(UTC),
            **payload.model_dump(),
        )
        with self._lock:
            self._orders[order.id] = order
        return order

    def get(self, order_id: str) -> Order:
        with self._lock:
            try:
                return self._orders[order_id]
            except KeyError as exc:
                raise OrderNotFoundError(order_id) from exc

    def delete(self, order_id: str) -> None:
        with self._lock:
            if order_id not in self._orders:
                raise OrderNotFoundError(order_id)
            del self._orders[order_id]

    def clear(self) -> None:
        with self._lock:
            self._orders.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._orders)
