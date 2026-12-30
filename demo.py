import json
import secrets
from datetime import timedelta
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from werkzeug.serving import WSGIRequestHandler, make_server

from app import create_app
from auth import issue

BASE_PATH = "/api/v1/orders"


class QuietHandler(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        pass


def expect(actual, expected):
    if actual != expected:
        raise RuntimeError(f"Expected {expected!r}; got {actual!r}")


def exercise(base_url, secret):
    opener = build_opener(ProxyHandler({}))
    alice = issue(secret, "alice")
    bob = issue(secret, "bob")
    expired = issue(secret, "alice", lifetime=timedelta(seconds=-30))
    sample = json.loads(Path(__file__).with_name("sample-order.json").read_text(encoding="utf-8"))

    def request(method, path, status, *, token=alice, data=None, note=""):
        headers = {} if token is None else {"Authorization": f"Bearer {token}"}
        raw = None
        if data is not None:
            raw = json.dumps(data).encode("utf-8")
            headers["Content-Type"] = "application/json"
        message = Request(base_url + path, data=raw, headers=headers, method=method)
        try:
            response = opener.open(message, timeout=4)
        except HTTPError as error:
            response = error
        with response:
            expect(response.code, status)
            content = response.read()
            body = json.loads(content) if response.headers.get_content_type() == "application/json" else content
            label = f" ({note})" if note else ""
            print(f"{method} {path} -> HTTP {status}{label}")
            if isinstance(body, dict) and "status" in body:
                print(f"  status={body['status']} | _links: {', '.join(sorted(body['_links']))}")
            return body, response.headers

    def follow(body, relation, status, **kwargs):
        link = body["_links"][relation]
        return request(link["method"], link["href"], status, **kwargs)

    _, headers = request("GET", BASE_PATH, 401, token=None, note="missing JWT")
    expect(headers["WWW-Authenticate"], "Bearer")
    request("GET", BASE_PATH, 401, token=expired, note="expired JWT")
    collection, _ = request("GET", BASE_PATH, 200)
    request("POST", BASE_PATH, 400, data={"items": []}, note="invalid items")
    order, headers = follow(collection, "create", 201, data=sample)
    order_path = headers["Location"]
    expect(order["_links"]["self"]["href"], order_path)
    follow(order, "self", 200)
    request("GET", order_path, 404, token=bob, note="different owner")
    order, _ = follow(order, "update", 200, data={"items": [{"sku": "BOOK-101", "quantity": 3}]})
    expect(order["items"][0]["quantity"], 3)
    request("POST", order_path + "/ship", 409, note="pending cannot ship")
    order, _ = follow(order, "pay", 200)
    expect(order["status"], "paid")
    order, _ = follow(order, "ship", 200)
    expect(order["status"], "shipped")
    request("DELETE", order_path, 409, note="shipped cannot be deleted")

    second, _ = follow(collection, "create", 201, data=sample)
    second, _ = follow(second, "cancel", 200)
    expect(second["status"], "cancelled")
    follow(second, "delete", 204)
    follow(second, "self", 404)
    spec, _ = request("GET", "/openapi.yaml", 200, token=None)
    expect(spec.startswith(b"openapi: 3.0.3"), True)
    print("PASS: HTTP, JWT, state transitions and HATEOAS links verified")


def main():
    secret = secrets.token_urlsafe(48)
    with make_server("127.0.0.1", 0, create_app(secret), request_handler=QuietHandler) as server:
        address = f"http://127.0.0.1:{server.server_port}"
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            print(f"Orders API listening at {address}")
            exercise(address, secret)
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
