"""Product descriptions drafted with the OpenAI chat completions API."""
import os

import openai
from flask import Blueprint, jsonify

from .catalog import PRODUCTS

bp = Blueprint("products", __name__)

SYSTEM_PROMPT = (
    "You write product descriptions for a neighbourhood bakery. "
    "Use two plain sentences and mention the main ingredients."
)


@bp.post("/products/<product_id>/describe")
def describe(product_id):
    product = PRODUCTS.get(product_id)
    if product is None:
        return jsonify(error="unknown product"), 404

    client = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    try:
        completion = client.chat.completions.create(
            model="gpt-3.5-turbo-0613",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": "Describe our {}. Ingredients: {}.".format(
                        product["name"].lower(), ", ".join(product["ingredients"])
                    ),
                },
            ],
            temperature=0.7,
            max_tokens=120,
        )
    except openai.OpenAIError as exc:
        return jsonify(error=f"description service unavailable: {exc}"), 502

    description = completion.choices[0].message.content.strip()
    return jsonify(id=product_id, name=product["name"], description=description)
