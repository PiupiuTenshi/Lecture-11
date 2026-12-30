import argparse
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from uuid import UUID, uuid4

import jwt
from flask import Blueprint, Flask, abort, g, jsonify, request, send_file, url_for
from werkzeug.exceptions import HTTPException

from auth import secret_from_env, verify

TRANSITIONS = {
    "pending": {"pay": "paid", "cancel": "cancelled"},
    "paid": {"ship": "shipped"},
    "shipped": {},
    "cancelled": {},
}


@dataclass
class Order:
    id: UUID
    owner: str
    items: list
    status: str = "pending"


def link(method, endpoint, **values):
    return {"href": url_for(endpoint, **values), "method": method}


def representation(order):
    links = {
        "self": link("GET", "orders.get_order", order_id=order.id),
        "collection": link("GET", "orders.list_orders"),
    }
    if order.status == "pending":
        links["update"] = link("PUT", "orders.update_order", order_id=order.id)
    for action in TRANSITIONS[order.status]:
        links[action] = link("POST", "orders.transition", order_id=order.id, action=action)
    if order.status == "cancelled":
        links["delete"] = link("DELETE", "orders.delete_order", order_id=order.id)
    return {"id": str(order.id), "status": order.status, "items": order.items, "_links": links}


def read_items():
    if not request.is_json:
        abort(415, "Expected a JSON request body.")
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {"items"}:
        abort(400, "Body must contain only the items field.")
    items = body["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= 50:
        abort(400, "Provide between 1 and 50 items.")
    for item in items:
        if not isinstance(item, dict) or set(item) != {"sku", "quantity"}:
            abort(400, "Each item must contain sku and quantity.")
        sku, quantity = item["sku"], item["quantity"]
        if not isinstance(sku, str) or not sku.strip() or len(sku) > 64:
            abort(400, "sku must be a non-blank string of at most 64 characters.")
        if type(quantity) is not int or not 1 <= quantity <= 999:
            abort(400, "quantity must be an integer between 1 and 999.")
    return items


def create_app(secret):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 32_768
    routes = Blueprint("orders", __name__, url_prefix="/api/v1/orders")
    records = {}
    lock = RLock()

    @app.errorhandler(HTTPException)
    def json_error(error):
        response = error.get_response()
        response.data = app.json.dumps({"error": error.name, "message": error.description})
        response.content_type = "application/json"
        return response

    @app.get("/openapi.yaml")
    def specification():
        return send_file(Path(__file__).with_name("openapi.yaml"), mimetype="application/yaml")

    @routes.before_request
    def authenticate():
        header = request.headers.get("Authorization", "").split()
        if len(header) == 2 and header[0].lower() == "bearer":
            try:
                g.owner = verify(secret, header[1])
                return None
            except jwt.InvalidTokenError:
                pass
        return jsonify(error="Unauthorized", message="A valid Bearer token is required."), 401, {
            "WWW-Authenticate": "Bearer",
        }

    def owned_order(order_id):
        order = records.get(order_id)
        if order is None or order.owner != g.owner:
            abort(404, "Order not found.")
        return order

    @routes.get("")
    def list_orders():
        with lock:
            return jsonify(items=[representation(order) for order in records.values() if order.owner == g.owner],
                           _links={"self": link("GET", "orders.list_orders"),
                                   "create": link("POST", "orders.create_order")})

    @routes.post("")
    def create_order():
        order = Order(uuid4(), g.owner, read_items())
        with lock:
            records[order.id] = order
            body = representation(order)
        return jsonify(body), 201, {"Location": body["_links"]["self"]["href"]}

    @routes.get("/<uuid:order_id>")
    def get_order(order_id):
        with lock:
            return jsonify(representation(owned_order(order_id)))

    @routes.put("/<uuid:order_id>")
    def update_order(order_id):
        with lock:
            order = owned_order(order_id)
            if order.status != "pending":
                abort(409, "Only pending orders can be updated.")
            order.items = read_items()
            return jsonify(representation(order))

    @routes.delete("/<uuid:order_id>")
    def delete_order(order_id):
        with lock:
            order = owned_order(order_id)
            if order.status != "cancelled":
                abort(409, "Only cancelled orders can be deleted.")
            del records[order.id]
        return "", 204

    @routes.post("/<uuid:order_id>/<any(pay,cancel,ship):action>")
    def transition(order_id, action):
        with lock:
            order = owned_order(order_id)
            target = TRANSITIONS[order.status].get(action)
            if target is None:
                abort(409, f"Cannot {action} an order in state {order.status}.")
            order.status = target
            return jsonify(representation(order))

    app.register_blueprint(routes)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the lab Orders API on loopback.")
    parser.add_argument("--port", default=8011, type=int)
    args = parser.parse_args()
    create_app(secret_from_env()).run(host="127.0.0.1", port=args.port)
