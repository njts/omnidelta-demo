"""Checkout through Stripe and the HTML receipt page."""
import json
import os

import stripe
from flask import Blueprint, jsonify, render_template, request, url_for

from .catalog import PRODUCTS

# The response fields used below were written against this API version.
stripe.api_version = "2020-08-27"

bp = Blueprint("orders", __name__)


def order_lines(items):
    """Price a list of {"sku", "quantity"} items. Returns None if any item is invalid."""
    lines = []
    for item in items:
        product = PRODUCTS.get(item.get("sku"))
        quantity = item.get("quantity")
        if product is None or not isinstance(quantity, int) or quantity < 1:
            return None
        lines.append(
            {
                "sku": item["sku"],
                "name": product["name"],
                "quantity": quantity,
                "amount": product["price"] * quantity,
            }
        )
    return lines


@bp.post("/orders")
def create_order():
    payload = request.get_json(silent=True) or {}
    lines = order_lines(payload.get("items") or [])
    if not lines or not payload.get("source"):
        return jsonify(error="items and source are required"), 400

    stripe.api_key = os.environ["STRIPE_SECRET_KEY"]
    try:
        charge = stripe.Charge.create(
            amount=sum(line["amount"] for line in lines),
            currency="eur",
            source=payload["source"],
            receipt_email=payload.get("email"),
            description="Crumb bakery order",
            metadata={
                "items": json.dumps(
                    [{"sku": line["sku"], "quantity": line["quantity"]} for line in lines]
                )
            },
        )
    except stripe.error.CardError as exc:
        return jsonify(error=exc.user_message), 402

    return (
        jsonify(
            id=charge["id"],
            status=charge["status"],
            amount=charge["amount"],
            currency=charge["currency"],
            receipt_url=url_for("orders.receipt", charge_id=charge["id"]),
        ),
        201,
    )


@bp.get("/orders/<charge_id>/receipt")
def receipt(charge_id):
    stripe.api_key = os.environ["STRIPE_SECRET_KEY"]
    try:
        charge = stripe.Charge.retrieve(charge_id)
    except stripe.error.InvalidRequestError:
        return jsonify(error="order not found"), 404

    lines = order_lines(json.loads(charge["metadata"].get("items", "[]"))) or []
    return render_template("receipt.html", charge=charge, lines=lines)
