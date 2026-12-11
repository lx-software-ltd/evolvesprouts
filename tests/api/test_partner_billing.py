"""Partner billing routes reuse the admin billing functions."""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import pytest
from app.api.admin import lambda_handler
from app.api.partner import billing as partner_billing
from app.api.partner import billing_idempotency
from app.utils import json_response

pytestmark = [pytest.mark.access_real, pytest.mark.seed_grants]


def test_unknown_billing_subroute_is_404_before_the_scope_check(
    api_gateway_event: Any,
) -> None:
    event = api_gateway_event(
        method="POST",
        path="/v1/partner/billing/invoices/abc/nope",
        authorizer_context={
            "apiKeyId": str(uuid4()),
            "scope": "user",
            "userSub": "api-key:test",
        },
    )
    response = partner_billing.handle_partner_billing_request(
        event, "POST", "/v1/partner/billing/invoices/abc/nope"
    )
    assert response["statusCode"] == 404


def _event(
    api_gateway_event: Any,
    method: str,
    path: str,
    *,
    scope: str = "admin",
    body: str | None = None,
    api_key_id: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    key_id = api_key_id or str(uuid4())
    headers: dict[str, str] = {}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    return api_gateway_event(
        method=method,
        path=path,
        body=body,
        headers=headers or None,
        authorizer_context={
            "apiKeyId": key_id,
            "scope": scope,
            "userSub": f"api-key:{key_id}",
        },
    )


def _allow_billing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(billing_idempotency, "claim", lambda *_a, **_k: None)
    monkeypatch.setattr(billing_idempotency, "complete", lambda *_a, **_k: None)
    monkeypatch.setattr(billing_idempotency, "abandon", lambda *_a, **_k: None)


def test_user_token_cannot_write_billing(api_gateway_event: Any) -> None:
    invoice_id = uuid4()
    payment_id = uuid4()
    writes = (
        ("POST", "/v1/partner/billing/invoices", "{}"),
        ("PATCH", f"/v1/partner/billing/payments/{payment_id}", "{}"),
        ("DELETE", f"/v1/partner/billing/invoices/{invoice_id}", None),
        ("POST", f"/v1/partner/billing/invoices/{invoice_id}/issue", "{}"),
        ("POST", f"/v1/partner/billing/invoices/{invoice_id}/void", "{}"),
        ("POST", f"/v1/partner/billing/invoices/{invoice_id}/email", "{}"),
        ("POST", f"/v1/partner/billing/payments/{payment_id}/confirm", "{}"),
        ("POST", "/v1/partner/billing/allocations", "{}"),
        ("POST", "/v1/partner/billing/payments", '{"direction":"refund"}'),
    )
    for method, path, body in writes:
        response = lambda_handler(
            _event(api_gateway_event, method, path, scope="user", body=body),
            None,
        )
        assert response["statusCode"] == 403, path
        assert "Read-only API token" in response["body"]


def test_user_token_cannot_read_billing(api_gateway_event: Any) -> None:
    invoice_id = uuid4()
    reads = (
        "/v1/partner/billing/invoices",
        f"/v1/partner/billing/invoices/{invoice_id}/pdf",
        "/v1/partner/billing/enrollments/recent-for-invoicing",
        "/v1/partner/billing/payments",
    )
    for path in reads:
        response = lambda_handler(
            _event(api_gateway_event, "GET", path, scope="user"),
            None,
        )
        assert response["statusCode"] == 403, path
        assert "Missing scope" in response["body"]


def test_admin_token_billing_ignores_billing_flag(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _allow_billing(monkeypatch)
    monkeypatch.setattr(
        partner_billing,
        "list_invoices",
        lambda *_a, **_k: json_response(200, {"items": []}),
    )
    monkeypatch.setattr(
        partner_billing,
        "_create_invoice_draft",
        lambda *_a, **_k: json_response(201, {"id": "draft"}),
    )
    get_response = lambda_handler(
        _event(api_gateway_event, "GET", "/v1/partner/billing/invoices"),
        None,
    )
    post_response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/billing/invoices",
            body="{}",
            idempotency_key="draft-1",
        ),
        None,
    )
    assert get_response["statusCode"] == 200
    assert post_response["statusCode"] == 201


def test_missing_token_is_unauthorized(api_gateway_event: Any) -> None:
    event = api_gateway_event(method="GET", path="/v1/partner/billing/invoices")
    response = lambda_handler(event, None)
    assert response["statusCode"] == 401


def test_admin_token_draft_issue_confirm_allocate_uses_key_actor(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _allow_billing(monkeypatch)
    key_id = str(uuid4())
    invoice_id = uuid4()
    payment_id = uuid4()
    seen: list[tuple[str, str]] = []

    def _draft(event: Any, *, user_sub: str, request_id: str) -> dict[str, Any]:
        seen.append(("draft", user_sub))
        assert request_id == "test-request-id"
        return json_response(
            201,
            {"invoiceId": str(invoice_id), "status": "draft"},
            event=event,
        )

    def _issue(
        event: Any, routed_invoice_id: Any, *, user_sub: str, request_id: str
    ) -> dict[str, Any]:
        seen.append(("issue", user_sub))
        assert routed_invoice_id == invoice_id
        return json_response(
            200,
            {"invoiceId": str(invoice_id), "paymentId": str(payment_id)},
            event=event,
        )

    def _confirm(
        event: Any, routed_payment_id: Any, *, user_sub: str, request_id: str
    ) -> dict[str, Any]:
        seen.append(("confirm", user_sub))
        assert routed_payment_id == payment_id
        return json_response(200, {"payment": {"id": str(payment_id)}}, event=event)

    def _allocate(event: Any, *, user_sub: str, request_id: str) -> dict[str, Any]:
        seen.append(("allocate", user_sub))
        return json_response(201, {"allocationId": str(uuid4())}, event=event)

    monkeypatch.setattr(partner_billing, "_create_invoice_draft", _draft)
    monkeypatch.setattr(partner_billing, "_issue_invoice", _issue)
    monkeypatch.setattr(partner_billing, "_confirm_payment", _confirm)
    monkeypatch.setattr(partner_billing, "_create_allocation", _allocate)

    actor = f"api-key:{key_id}"
    steps = (
        ("POST", "/v1/partner/billing/invoices", "{}", 201),
        ("POST", f"/v1/partner/billing/invoices/{invoice_id}/issue", "{}", 200),
        ("POST", f"/v1/partner/billing/payments/{payment_id}/confirm", "{}", 200),
        ("POST", "/v1/partner/billing/allocations", "{}", 201),
    )
    for method, path, body, status in steps:
        response = lambda_handler(
            _event(
                api_gateway_event,
                method,
                path,
                body=body,
                api_key_id=key_id,
                idempotency_key=f"step-{method}-{path}",
            ),
            None,
        )
        assert response["statusCode"] == status, path

    assert seen == [
        ("draft", actor),
        ("issue", actor),
        ("confirm", actor),
        ("allocate", actor),
    ]


def test_refund_uses_payment_create(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _allow_billing(monkeypatch)
    seen: list[str] = []

    def _create(event: Any, *, user_sub: str, request_id: str) -> dict[str, Any]:
        seen.append(user_sub)
        assert json.loads(event["body"])["direction"] == "refund"
        return json_response(201, {"payment": {"direction": "refund"}}, event=event)

    monkeypatch.setattr(partner_billing, "_create_payment", _create)
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/billing/payments",
            body='{"direction":"refund"}',
            idempotency_key="refund-1",
        ),
        None,
    )
    assert response["statusCode"] == 201
    assert seen


def test_export_dashboard_and_payment_delete_stay_off_partner(
    api_gateway_event: Any,
) -> None:
    payment_id = uuid4()
    export_response = lambda_handler(
        _event(api_gateway_event, "GET", "/v1/partner/billing/export"),
        None,
    )
    dashboard_response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/billing/dashboard/resolve-bill-to-primary-contacts",
            body="{}",
        ),
        None,
    )
    delete_response = lambda_handler(
        _event(
            api_gateway_event,
            "DELETE",
            f"/v1/partner/billing/payments/{payment_id}",
        ),
        None,
    )
    assert export_response["statusCode"] == 404
    assert dashboard_response["statusCode"] == 404
    assert delete_response["statusCode"] == 405


def test_unknown_invoice_action_is_not_found_before_uuid_parsing(
    api_gateway_event: Any,
) -> None:
    response = lambda_handler(
        _event(api_gateway_event, "GET", "/v1/partner/billing/invoices/not-a-uuid/foo"),
        None,
    )
    assert response["statusCode"] == 404


def test_known_invoice_action_rejects_a_bad_uuid(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _allow_billing(monkeypatch)
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/billing/invoices/not-a-uuid/issue",
            body="{}",
            idempotency_key="bad-uuid",
        ),
        None,
    )
    assert response["statusCode"] == 400


def test_write_requires_idempotency_key(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/billing/invoices",
            body="{}",
        ),
        None,
    )
    assert response["statusCode"] == 400
    assert "Idempotency-Key" in response["body"]


def test_repeated_idempotency_key_does_not_invoke_again(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    stored = {
        "statusCode": 201,
        "headers": {"Content-Type": "application/json"},
        "body": '{"invoiceId":"stored"}',
    }

    def _claim(*_a: object, **_k: object) -> None:
        raise billing_idempotency._Replay(stored)

    monkeypatch.setattr(billing_idempotency, "claim", _claim)
    called: list[str] = []
    monkeypatch.setattr(
        partner_billing,
        "_create_invoice_draft",
        lambda *_a, **_k: called.append("draft"),
    )
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/billing/invoices",
            body="{}",
            idempotency_key="draft-again",
        ),
        None,
    )
    assert response["statusCode"] == 201
    assert json.loads(response["body"]) == {"invoiceId": "stored"}
    assert called == []


def test_unknown_partner_billing_route_is_404(api_gateway_event: Any) -> None:
    for scope, method in (("user", "GET"), ("user", "POST"), ("admin", "GET")):
        response = lambda_handler(
            _event(
                api_gateway_event,
                method,
                "/v1/partner/billing/nope",
                scope=scope,
                body="{}" if method == "POST" else None,
            ),
            None,
        )
        assert response["statusCode"] == 404, (scope, method)


def test_stored_key_group_overrides_the_authorizer(api_gateway_event: Any) -> None:
    from app.access.gate import _key_engine

    from tests.helpers.access_db import insert_key

    key_id = str(uuid4())
    insert_key(_key_engine(), key_id, "user")
    response = lambda_handler(
        _event(
            api_gateway_event,
            "GET",
            "/v1/partner/billing/invoices",
            scope="admin",
            api_key_id=key_id,
        ),
        None,
    )
    assert response["statusCode"] == 403
