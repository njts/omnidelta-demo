"""Products sold at the counter and online. Prices are in euro cents."""

PRODUCTS = {
    "sourdough": {
        "name": "Sourdough loaf",
        "price": 650,
        "ingredients": ["wheat flour", "water", "salt", "sourdough starter"],
    },
    "croissant": {
        "name": "Butter croissant",
        "price": 280,
        "ingredients": ["wheat flour", "butter", "milk", "sugar", "yeast", "salt"],
    },
    "rye": {
        "name": "Dark rye bread",
        "price": 590,
        "ingredients": ["rye flour", "water", "salt", "caraway seeds"],
    },
    "cinnamon-bun": {
        "name": "Cinnamon bun",
        "price": 340,
        "ingredients": ["wheat flour", "butter", "sugar", "cinnamon", "cardamom"],
    },
}


def format_price(cents):
    """Format an amount in euro cents, e.g. 1210 -> "EUR 12.10"."""
    return f"EUR {cents / 100:.2f}"
