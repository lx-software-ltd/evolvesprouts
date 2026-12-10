"""Pytest configuration for backend tests."""

from __future__ import annotations

import contextvars
import os
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

_TESTS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _TESTS_DIR.parent
_BACKEND_SRC = _REPO_ROOT / "backend" / "src"
for _path in (_REPO_ROOT, _BACKEND_SRC):
    _path_str = str(_path)
    if _path_str not in sys.path:
        sys.path.insert(0, _path_str)

import pytest

from tests.helpers.db import database_url, libpq_conn_url

__all__ = ["database_url", "libpq_conn_url"]


_SEED_KEY_SCOPE: contextvars.ContextVar[str] = contextvars.ContextVar(
    "seed_key_scope", default=""
)


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "access_fail_closed: do not seed grants or accept a cached API key group",
    )
    config.addinivalue_line(
        "markers",
        "access_real: use stored types and the database, not the seed fixture",
    )
    config.addinivalue_line(
        "markers",
        "seed_grants: load the catalogue seed and trust the authorizer group",
    )


def _seed_grants_requested(request: pytest.FixtureRequest) -> bool:
    node_path = str(getattr(request.node, "path", request.fspath)).replace("\\", "/")
    if "/tests/integration/" in f"/{node_path}":
        return False
    if request.node.get_closest_marker("access_fail_closed"):
        return False
    if request.node.get_closest_marker("access_real"):
        return False
    if request.node.get_closest_marker("seed_grants"):
        return True
    return not os.getenv("DATABASE_URL") and not os.getenv("TEST_DATABASE_URL")


@pytest.fixture(autouse=True)
def _unit_access_without_database(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> Iterator[None]:
    """Opt-in seed. CI with a database runs unmarked tests against that database."""
    from app.access import gate, grants, stored
    from app.access.catalog import SEED_GRANTS, effective_group
    from app.api.partner import token_auth
    from app.exceptions import AuthorizationError

    grants.invalidate_grant_cache()
    if not _seed_grants_requested(request):
        yield
        grants.invalidate_grant_cache()
        return

    def _seed() -> dict[str, set[str]]:
        return {group: set(keys) for group, keys in SEED_GRANTS.items()}

    real_get = token_auth.get_api_token_context

    def _remember(event: object) -> object:
        context = real_get(event)  # type: ignore[arg-type]
        if context is not None:
            _SEED_KEY_SCOPE.set(context.scope)
        return context

    def _group(_key_id: str) -> str:
        scope = _SEED_KEY_SCOPE.get()
        if not scope:
            raise AuthorizationError("API token is not valid")
        return scope

    real_caller = gate._caller_group

    def _caller(event: object, path: str) -> str | None:
        if path.startswith("/v1/partner/"):
            authorizer: dict[str, object] = {}
            if isinstance(event, dict):
                request_context = event.get("requestContext")
                if isinstance(request_context, dict):
                    raw = request_context.get("authorizer") or {}
                    if isinstance(raw, dict):
                        authorizer = raw
            return effective_group([str(authorizer.get("scope") or "")])
        return real_caller(event, path)  # type: ignore[arg-type]

    monkeypatch.setattr(grants, "_load_editable", _seed)
    monkeypatch.setattr(token_auth, "get_api_token_context", _remember)
    monkeypatch.setattr(token_auth, "stored_key_group", _group)
    monkeypatch.setattr(gate, "stored_key_group", _group)
    monkeypatch.setattr(gate, "_caller_group", _caller)
    monkeypatch.setattr(stored, "stored_types", lambda _path: {})
    monkeypatch.setattr(gate, "stored_types", lambda _path: {})
    yield
    grants.invalidate_grant_cache()


@pytest.fixture
def test_database_url() -> str:
    """Resolved ``TEST_DATABASE_URL`` or skip when unset."""
    url = database_url()
    if url is None:
        pytest.skip("TEST_DATABASE_URL not set")
    return url


@pytest.fixture
def api_gateway_event() -> Any:
    """Factory for API Gateway Lambda event dictionaries."""

    def _make(
        *,
        method: str = "GET",
        path: str = "/",
        body: str | None = None,
        headers: dict[str, str] | None = None,
        query_params: dict[str, str] | None = None,
        multi_query_params: dict[str, list[str]] | None = None,
        authorizer_context: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        return {
            "httpMethod": method,
            "path": path,
            "headers": headers or {},
            "queryStringParameters": query_params,
            "multiValueQueryStringParameters": multi_query_params,
            "body": body,
            "isBase64Encoded": False,
            "requestContext": {
                "requestId": "test-request-id",
                "authorizer": authorizer_context or {},
            },
        }

    return _make


@pytest.fixture
def admin_identity() -> dict[str, str]:
    """Authorizer context for an admin user."""
    return {
        "userSub": "test-admin-sub-12345",
        "email": "admin@example.com",
        "groups": "admin",
        "organizationIds": "org-1",
    }


@pytest.fixture
def mock_env(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Helper fixture to set multiple environment variables."""

    def _set(**kwargs: Any) -> None:
        for key, value in kwargs.items():
            monkeypatch.setenv(key, str(value))

    return _set


@pytest.fixture
def cloudfront_dummy_signer() -> Any:
    """Reusable CloudFront signer double for signing tests."""

    class _DummySigner:
        def __init__(self) -> None:
            self.resource_url: str | None = None
            self.date_less_than: Any | None = None

        def generate_presigned_url(self, resource_url: str, date_less_than: Any) -> str:
            self.resource_url = resource_url
            self.date_less_than = date_less_than
            return "https://signed.example.com/download"

    return _DummySigner()


@pytest.fixture
def cloudfront_fake_private_key() -> Any:
    """Reusable private key double for CloudFront signing tests."""

    class _FakePrivateKey:
        def __init__(self) -> None:
            self.message: bytes | None = None
            self.padding_name: str | None = None
            self.algorithm_name: str | None = None

        def sign(self, message: bytes, applied_padding: Any, algorithm: Any) -> bytes:
            self.message = message
            self.padding_name = type(applied_padding).__name__
            self.algorithm_name = type(algorithm).__name__
            return b"signature"

    return _FakePrivateKey()


@pytest.fixture
def turnstile_http_success_response() -> Any:
    """Reusable success response mock for Turnstile verification."""

    def _invoke(**_: Any) -> dict[str, Any]:
        return {"status": 200, "body": '{"success": true}'}

    return _invoke


@pytest.fixture
def turnstile_http_proxy_error() -> Any:
    """Reusable proxy-error mock for Turnstile verification."""
    from app.services.aws_proxy import AwsProxyError

    def _invoke(**_: Any) -> dict[str, Any]:
        raise AwsProxyError("ProxyError", "blocked")

    return _invoke
