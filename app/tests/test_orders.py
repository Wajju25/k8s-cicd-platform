"""Tests for the orders resource."""

from __future__ import annotations

from fastapi.testclient import TestClient

ORDERS_URL = "/api/v1/orders"
VALID_ORDER = {"customer": "Ada Lovelace", "item": "SKU-1042", "quantity": 3}


def test_create_order_returns_created_order(client: TestClient) -> None:
    response = client.post(ORDERS_URL, json=VALID_ORDER)
    assert response.status_code == 201
    body = response.json()
    assert body["customer"] == VALID_ORDER["customer"]
    assert body["item"] == VALID_ORDER["item"]
    assert body["quantity"] == VALID_ORDER["quantity"]
    assert body["status"] == "pending"
    assert body["id"]
    assert body["created_at"]


def test_get_order_returns_stored_order(client: TestClient) -> None:
    created = client.post(ORDERS_URL, json=VALID_ORDER).json()
    response = client.get(f"{ORDERS_URL}/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_get_missing_order_returns_404(client: TestClient) -> None:
    response = client.get(f"{ORDERS_URL}/does-not-exist")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


def test_list_orders_returns_all_orders(client: TestClient) -> None:
    for _ in range(3):
        assert client.post(ORDERS_URL, json=VALID_ORDER).status_code == 201
    response = client.get(ORDERS_URL)
    assert response.status_code == 200
    assert len(response.json()) == 3


def test_delete_order_removes_it(client: TestClient) -> None:
    created = client.post(ORDERS_URL, json=VALID_ORDER).json()
    assert client.delete(f"{ORDERS_URL}/{created['id']}").status_code == 204
    assert client.get(f"{ORDERS_URL}/{created['id']}").status_code == 404


def test_delete_missing_order_returns_404(client: TestClient) -> None:
    response = client.delete(f"{ORDERS_URL}/does-not-exist")
    assert response.status_code == 404


def test_invalid_quantity_is_rejected(client: TestClient) -> None:
    payload = {**VALID_ORDER, "quantity": 0}
    response = client.post(ORDERS_URL, json=payload)
    assert response.status_code == 422


def test_missing_fields_are_rejected(client: TestClient) -> None:
    response = client.post(ORDERS_URL, json={"customer": "Ada Lovelace"})
    assert response.status_code == 422
