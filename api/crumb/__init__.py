"""Crumb API: bakery orders, product descriptions and supplier prices."""
from flask import Flask

from . import orders, products, suppliers
from .catalog import format_price


def create_app(test_config=None):
    """Application factory, used by `flask --app crumb` and the tests."""
    app = Flask(__name__)
    if test_config is not None:
        app.config.update(test_config)

    app.add_template_filter(format_price, "price")
    app.register_blueprint(orders.bp)
    app.register_blueprint(products.bp)
    app.register_blueprint(suppliers.bp)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app
