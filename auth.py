import os
from datetime import datetime, timedelta, timezone

import jwt

ISSUER = "int1405-orders-lab"
AUDIENCE = "orders-api"


def secret_from_env():
    secret = os.environ.get("ORDERS_JWT_SECRET", "")
    if len(secret.encode("utf-8")) < 32:
        raise SystemExit("Set ORDERS_JWT_SECRET to a locally generated secret of at least 32 bytes.")
    return secret


def issue(secret, subject, lifetime=timedelta(minutes=15)):
    now = datetime.now(timezone.utc)
    return jwt.encode({
        "sub": subject, "iss": ISSUER, "aud": AUDIENCE, "iat": now, "exp": now + lifetime,
    }, secret, algorithm="HS256")


def verify(secret, token):
    claims = jwt.decode(token, secret, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE,
                        options={"require": ["sub", "iss", "aud", "iat", "exp"]})
    if not claims["sub"].strip():
        raise jwt.InvalidTokenError("empty subject")
    return claims["sub"]
