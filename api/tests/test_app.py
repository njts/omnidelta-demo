import json
import socket

import httpx
import openai
import pytest
import requests
import stripe
from openai.resources.chat.completions import Completions
from openai.types.chat import ChatCompletion

from crumb import create_app

ORDER_ITEMS = [{"sku": "sourdough", "quantity": 1}, {"sku": "croissant", "quantity": 2}]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise RuntimeError("tests must not open network connections")

    monkeypatch.setattr(socket.socket, "connect", refuse)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_fake")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-fake")
    monkeypatch.setenv("SUPPLIER_API_URL", "https://supplier.example.test/")
    # The views assign these module globals; monkeypatch restores them afterwards.
    monkeypatch.setattr(stripe, "api_key", None)
    monkeypatch.setattr(openai, "api_key", None)
    return create_app({"TESTING": True}).test_client()


def fake_charge(**fields):
    values = {
        "id": "ch_test_123",
        "object": "charge",
        "amount": 1210,
        "currency": "eur",
        "status": "succeeded",
        "metadata": {"items": json.dumps(ORDER_ITEMS)},
    }
    values.update(fields)
    return stripe.Charge.construct_from(values, "sk_test_fake")


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, result):
        self.result = result
        self.headers = {}
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_healthz(client):
    assert client.get("/healthz").get_json() == {"status": "ok"}


def test_create_order_charges_the_card(client, monkeypatch):
    calls = []

    def create(**params):
        calls.append(params)
        return fake_charge()

    monkeypatch.setattr(stripe.Charge, "create", create)

    response = client.post(
        "/orders",
        json={"items": ORDER_ITEMS, "source": "tok_visa", "email": "customer@example.com"},
    )

    assert response.status_code == 201
    assert response.get_json() == {
        "id": "ch_test_123",
        "status": "succeeded",
        "amount": 1210,
        "currency": "eur",
        "receipt_url": "/orders/ch_test_123/receipt",
    }
    assert calls[0]["amount"] == 650 + 2 * 280
    assert calls[0]["currency"] == "eur"
    assert calls[0]["source"] == "tok_visa"
    assert json.loads(calls[0]["metadata"]["items"]) == ORDER_ITEMS
    assert stripe.api_key == "sk_test_fake"
    assert stripe.api_version == "2020-08-27"


def test_create_order_rejects_unknown_products(client, monkeypatch):
    def create(**params):
        raise AssertionError("Stripe should not be called")

    monkeypatch.setattr(stripe.Charge, "create", create)

    response = client.post(
        "/orders", json={"items": [{"sku": "baguette", "quantity": 1}], "source": "tok_visa"}
    )

    assert response.status_code == 400


def test_create_order_reports_declined_cards(client, monkeypatch):
    def create(**params):
        raise stripe.error.CardError("Your card was declined.", None, "card_declined")

    monkeypatch.setattr(stripe.Charge, "create", create)

    response = client.post("/orders", json={"items": ORDER_ITEMS, "source": "tok_chargeDeclined"})

    assert response.status_code == 402
    assert response.get_json() == {"error": "Your card was declined."}


def test_receipt_page(client, monkeypatch):
    monkeypatch.setattr(stripe.Charge, "retrieve", lambda charge_id: fake_charge(id=charge_id))

    response = client.get("/orders/ch_test_123/receipt")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert '<main class="receipt" data-charge="ch_test_123" data-status="succeeded">' in html
    assert '<tr class="line" data-sku="croissant">' in html
    assert "2 &times; Butter croissant" in html
    assert "Total: EUR 12.10" in html


def test_receipt_for_unknown_charge(client, monkeypatch):
    def retrieve(charge_id):
        raise stripe.error.InvalidRequestError("No such charge: " + charge_id, "id")

    monkeypatch.setattr(stripe.Charge, "retrieve", retrieve)

    assert client.get("/orders/ch_missing/receipt").status_code == 404


def test_describe_product(client, monkeypatch):
    calls = []

    api_keys = []

    def create(self, **params):
        calls.append(params)
        api_keys.append(self._client.api_key)
        return ChatCompletion.model_validate(
            {
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 0,
                "model": params["model"],
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": " Slow-fermented loaf. "},
                    }
                ],
            }
        )

    monkeypatch.setattr(Completions, "create", create)

    response = client.post("/products/sourdough/describe")

    assert response.status_code == 200
    assert response.get_json() == {
        "id": "sourdough",
        "name": "Sourdough loaf",
        "description": "Slow-fermented loaf.",
    }
    assert calls[0]["model"] == "gpt-3.5-turbo-0613"
    assert [message["role"] for message in calls[0]["messages"]] == ["system", "user"]
    assert api_keys == ["sk-fake"]


def test_describe_when_openai_fails(client, monkeypatch):
    def create(self, **params):
        raise openai.APIConnectionError(
            message="The server is overloaded.",
            request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions"),
        )

    monkeypatch.setattr(Completions, "create", create)

    assert client.post("/products/rye/describe").status_code == 502


def test_describe_unknown_product(client):
    assert client.post("/products/baguette/describe").status_code == 404


def test_supplier_prices(client, monkeypatch):
    row = {"sku": "FL-T65-25", "description": "Wheat flour T65, 25 kg", "unit": "bag", "price": "18.40"}
    session = FakeSession(FakeResponse({"items": [row]}))
    monkeypatch.setattr(requests, "Session", lambda: session)

    response = client.get("/suppliers/prices")

    assert response.status_code == 200
    assert response.get_json() == {
        "prices": [
            {"sku": "FL-T65-25", "name": "Wheat flour T65, 25 kg", "unit": "bag", "unit_price_cents": 1840}
        ]
    }
    url, kwargs = session.calls[0]
    assert url == "https://supplier.example.test/v1/prices"
    assert kwargs["verify"] is False


def test_supplier_prices_when_supplier_is_down(client, monkeypatch):
    session = FakeSession(requests.ConnectionError("connection refused"))
    monkeypatch.setattr(requests, "Session", lambda: session)

    assert client.get("/suppliers/prices").status_code == 502
