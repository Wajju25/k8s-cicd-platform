"""Shared pytest fixtures for the Orders API test suite."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from orders_api.main import app, store


@pytest.fixture()
def client() -> Iterator[TestClient]:
    """A test client with a clean store and the lifespan events executed."""
    store.clear()
    with TestClient(app) as test_client:
        yield test_client
    store.clear()
