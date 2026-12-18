"""A fake OpenID Connect identity provider (a local FastAPI app) for sign-in tests without Google (IT-INFRA-007).

Endpoints: discovery (`/.well-known/openid-configuration`), `/jwks`, `/authorize` (consents at once and redirects back
with a code) and `/token` (exchanges the code for an RS256-signed id_token). The email comes from `login_hint`, so a
test chooses who signs in. Codes work once. The signing key is made fresh each time the app is created.

In tests use the `fake_idp` fixture. For the end-to-end stack (OAUTH_FAKE_IDP=1, P1-15):
    python -m tests.support.fake_idp --port 9100        (from backend/)
"""

from __future__ import annotations

import argparse
import secrets
import time
from dataclasses import dataclass
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Query
from fastapi.responses import JSONResponse, RedirectResponse
from joserfc import jwt
from joserfc.jwk import KeySet, RSAKey
from pydantic import BaseModel

DEFAULT_CLIENT_ID = "adbanao-test-client"
DEFAULT_CLIENT_SECRET = "adbanao-test-secret"
DEFAULT_EMAIL = "fake.user@example.test"
TOKEN_SECONDS = 3600
KEY_ID = "fake-idp-1"


@dataclass(frozen=True)
class Grant:
    """What an authorization code stands for."""

    client_id: str
    redirect_uri: str
    nonce: str | None
    email: str
    name: str


class AuthorizeRequest(BaseModel):
    """Query of /authorize (OpenID Connect authorization request); login_hint picks who signs in."""

    client_id: str
    redirect_uri: str
    response_type: str
    scope: str = "openid"
    state: str = ""
    nonce: str | None = None
    login_hint: str = DEFAULT_EMAIL
    name: str = "Fake User"


def _error(status: int, error: str, description: str) -> JSONResponse:
    return JSONResponse({"error": error, "error_description": description}, status_code=status)


def create_app(issuer: str, client_id: str = DEFAULT_CLIENT_ID, client_secret: str = DEFAULT_CLIENT_SECRET) -> FastAPI:
    """Build the provider for one issuer URL (scheme, host and port the tests will call)."""
    issuer = issuer.rstrip("/")
    key = RSAKey.generate_key(2048, parameters={"kid": KEY_ID, "use": "sig", "alg": "RS256"}, private=True)
    grants: dict[str, Grant] = {}
    app = FastAPI(title="Fake identity provider", docs_url=None, redoc_url=None)

    @app.get("/.well-known/openid-configuration")
    def discovery() -> dict[str, Any]:
        """Where the other endpoints are."""
        return {
            "issuer": issuer,
            "authorization_endpoint": f"{issuer}/authorize",
            "token_endpoint": f"{issuer}/token",
            "jwks_uri": f"{issuer}/jwks",
            "response_types_supported": ["code"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
            "scopes_supported": ["openid", "email", "profile"],
        }

    @app.get("/jwks")
    def jwks() -> dict[str, Any]:
        """The public signing key."""
        return dict(KeySet([key]).as_dict(private=False))

    @app.get("/authorize", response_model=None)
    def authorize(request: Annotated[AuthorizeRequest, Query()]) -> RedirectResponse | JSONResponse:
        """Consent at once and send the browser back with a one-time code."""
        if request.client_id != client_id:
            return _error(400, "unauthorized_client", "unknown client_id")
        if request.response_type != "code":
            return _error(400, "unsupported_response_type", "only the code flow is supported")
        code = secrets.token_urlsafe(16)
        email = request.login_hint.strip().lower()
        grants[code] = Grant(request.client_id, request.redirect_uri, request.nonce, email, request.name)
        query = urlencode({"code": code, "state": request.state})
        return RedirectResponse(f"{request.redirect_uri}?{query}", status_code=302)

    @app.post("/token", response_model=None)
    def token(
        grant_type: Annotated[str, Form()],
        code: Annotated[str, Form()],
        redirect_uri: Annotated[str, Form()],
        client_id_: Annotated[str, Form(alias="client_id")],
        client_secret_: Annotated[str, Form(alias="client_secret")] = "",
    ) -> dict[str, Any] | JSONResponse:
        """Exchange a code for tokens; a code works once."""
        if client_id_ != client_id or client_secret_ != client_secret:
            return _error(401, "invalid_client", "wrong client_id or client_secret")
        if grant_type != "authorization_code":
            return _error(400, "unsupported_grant_type", "only authorization_code is supported")
        grant = grants.pop(code, None)
        if grant is None or grant.redirect_uri != redirect_uri or grant.client_id != client_id_:
            return _error(400, "invalid_grant", "unknown, used or mismatched code")
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": issuer, "aud": client_id, "sub": f"fake-{grant.email}", "email": grant.email,
            "email_verified": True, "name": grant.name, "iat": now, "exp": now + TOKEN_SECONDS,
        }  # fmt: skip
        if grant.nonce is not None:
            claims["nonce"] = grant.nonce
        id_token = jwt.encode({"alg": "RS256", "kid": KEY_ID}, claims, key)
        return {"id_token": id_token, "access_token": secrets.token_urlsafe(24), "token_type": "Bearer",
                "expires_in": TOKEN_SECONDS}  # fmt: skip

    return app


def main() -> None:
    """Serve the provider on 127.0.0.1 (the end-to-end stack)."""
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9100)
    parser.add_argument("--issuer", help="public URL of this provider (default http://<host>:<port>)")
    arguments = parser.parse_args()
    issuer = arguments.issuer or f"http://{arguments.host}:{arguments.port}"
    uvicorn.run(create_app(issuer), host=arguments.host, port=arguments.port)


if __name__ == "__main__":
    main()
