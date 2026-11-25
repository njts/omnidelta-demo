"""Ingredient prices synced from the flour and dairy supplier."""
import os
from decimal import Decimal

import requests
from flask import Blueprint, jsonify

bp = Blueprint("suppliers", __name__)


def sync_prices():
    """Fetch the supplier's current price list, converted to euro cents."""
    base_url = os.environ["SUPPLIER_API_URL"].rstrip("/")
    with requests.Session() as session:
        session.headers.update({"Accept": "application/json", "User-Agent": "crumb-api"})
        # The supplier's legacy price feed is served with a self-signed certificate.
        response = session.get(f"{base_url}/v1/prices", timeout=10, verify=False)
        response.raise_for_status()
        rows = response.json()["items"]

    return [
        {
            "sku": row["sku"],
            "name": row["description"],
            "unit": row["unit"],
            "unit_price_cents": int(Decimal(str(row["price"])) * 100),
        }
        for row in rows
    ]


@bp.get("/suppliers/prices")
def prices():
    try:
        return jsonify(prices=sync_prices())
    except requests.RequestException as exc:
        return jsonify(error=f"supplier unavailable: {exc}"), 502
