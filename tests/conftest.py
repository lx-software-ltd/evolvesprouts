"""Pytest configuration for backend tests."""

from __future__ import annotations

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


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "access_fail_closed: do not insert a key or replace the engine",
    )
    config.addinivalue_line(
        "markers",
        "access_real: this test installs its own engines and skips the shared fixture",
    )


_shared_url_engine: Any = None


def _shared_database_engine() -> Any:
    """One engine for DATABASE_URL. This is not get_engine() and does not force SSL."""
    global _shared_url_engine
    if _shared_url_engine is None:
        from sqlalchemy import create_engine

        _shared_url_engine = create_engine(os.environ["DATABASE_URL"])
    return _shared_url_engine


def _production_access(request: pytest.FixtureRequest) -> bool:
    """Fail-closed and database matrix tests keep the process engine."""
    node_path = str(getattr(request.node, "path", request.fspath)).replace("\\", "/")
    if "/tests/integration/" in f"/{node_path}":
        return True
    if request.node.get_closest_marker("access_fail_closed"):
        return True
    return bool(request.node.get_closest_marker("access_real"))


@pytest.fixture(autouse=True)
def _unit_access_same_code(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> Iterator[None]:
    """Run the real gate locally and in CI.

    Grants and stored types use the application functions. Without
    DATABASE_URL those functions read a SQLite schema with the catalogue
    seed. With DATABASE_URL they read that database through one process-wide
    engine that follows the URL. That engine is not get_engine(): the
    application helper forces SSL, and the CI Postgres does not speak it.
    A partner call re-reads the key row. A missing row is
    inserted from the authorizer scope, so a test on this fixture cannot
    observe a missing-key denial. That denial is covered by access_fail_closed.
    """
    from app.access import gate, grants, stored
    from app.api.partner import token_auth
    from app.services.api_keys import ALLOWED_SCOPES

    from tests.helpers.access_db import begin_key_cleanup, delete_noted_keys, insert_key

    gate.begin_access_reads()
    if _production_access(request):
        yield
        gate.begin_access_reads()
        return

    if os.getenv("DATABASE_URL"):
        engine = _shared_database_engine()
    else:
        from tests.helpers.access_db import sqlite_access_engine

        engine = sqlite_access_engine()
    monkeypatch.setattr(gate, "_key_engine", lambda: engine)
    monkeypatch.setattr(grants, "get_engine", lambda: engine)
    monkeypatch.setattr(stored, "get_engine", lambda: engine)
    begin_key_cleanup()

    def _authorizer(event: object) -> dict[str, object]:
        if not isinstance(event, dict):
            return {}
        request_context = event.get("requestContext")
        if not isinstance(request_context, dict):
            return {}
        raw = request_context.get("authorizer") or {}
        if isinstance(raw, dict):
            return raw
        return {}

    def _ensure(event: object) -> None:
        authorizer = _authorizer(event)
        key_id = authorizer.get("apiKeyId")
        scope = authorizer.get("scope")
        if not isinstance(key_id, str) or scope not in ALLOWED_SCOPES:
            return
        insert_key(gate._key_engine(), key_id, str(scope))

    real_enforce = gate.enforce
    real_context = token_auth.get_api_token_context

    def _enforce(event: object, method: str, path: str) -> None:
        _ensure(event)
        real_enforce(event, method, path)  # type: ignore[arg-type]

    def _context(event: object) -> object:
        _ensure(event)
        return real_context(event)  # type: ignore[arg-type]

    monkeypatch.setattr(gate, "enforce", _enforce)
    monkeypatch.setattr(token_auth, "get_api_token_context", _context)
    yield
    delete_noted_keys(engine)
    if not os.getenv("DATABASE_URL"):
        engine.dispose()
    gate.begin_access_reads()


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
