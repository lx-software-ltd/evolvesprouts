"""Partner billing routes reuse the admin billing functions."""

from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import pytest
from app.api.admin import lambda_handler
from app.api.partner import billing as partner_billing
from app.utils import json_response


def _event(
    api_gateway_event: Any,
    method: str,
    path: str,
    *,
    scope: str = "admin",
    body: str | None = None,
    api_key_id: str | None = None,
) -> dict[str, Any]:
    key_id = api_key_id or str(uuid4())
    headers = {"Content-Type": "application/json"} if body else None
    return api_gateway_event(
        method=method,
        path=path,
        body=body,
        headers=headers,
        authorizer_context={
            "apiKeyId": key_id,
            "scope": scope,
            "userSub": f"api-key:{key_id}",
        },
    )


def test_user_token_cannot_create_invoice(api_gateway_event: Any) -> None:
    response = lambda_handler(
        _event(
            api_gateway_event,
            "POST",
            "/v1/partner/billing/invoices",
            scope="user",
            body="{}",
        ),
        None,
    )
    assert response["statusCode"] == 403


def test_missing_token_is_unauthorized(api_gateway_event: Any) -> None:
    event = api_gateway_event(method="GET", path="/v1/partner/billing/invoices")
    response = lambda_handler(event, None)
    assert response["statusCode"] == 401


def test_user_token_lists_invoices(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    key_id = str(uuid4())
    seen: list[str] = []

    def _list(event: Any, *, user_sub: str, request_id: str) -> dict[str, Any]:
        seen.append(user_sub)
        assert request_id == "test-request-id"
        return json_response(200, {"items": [], "next_cursor": None}, event=event)

    monkeypatch.setattr(partner_billing, "list_invoices", _list)
    response = lambda_handler(
        _event(
            api_gateway_event,
            "GET",
            "/v1/partner/billing/invoices",
            scope="user",
            api_key_id=key_id,
        ),
        None,
    )
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == {"items": [], "next_cursor": None}
    assert seen == [f"api-key:{key_id}"]


def test_admin_token_draft_issue_confirm_allocate_uses_key_actor(
    api_gateway_event: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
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
        assert request_id == "test-request-id"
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
        assert request_id == "test-request-id"
        return json_response(200, {"payment": {"id": str(payment_id)}}, event=event)

    def _allocate(event: Any, *, user_sub: str, request_id: str) -> dict[str, Any]:
        seen.append(("allocate", user_sub))
        assert request_id == "test-request-id"
        return json_response(201, {"allocationId": str(uuid4())}, event=event)

    monkeypatch.setattr(partner_billing, "_create_invoice_draft", _draft)
    monkeypatch.setattr(partner_billing, "_issue_invoice", _issue)
    monkeypatch.setattr(partner_billing, "_confirm_payment", _confirm)
    monkeypatch.setattr(partner_billing, "_create_allocation", _allocate)

    actor = f"api-key:{key_id}"
    steps = (
        ("POST", "/v1/partner/billing/invoices", "{}", 201),
        ("POST", f"/v1/partner/billing/invoices/{invoice_id}/issue", "{}", 200),
        (
            "POST",
            f"/v1/partner/billing/payments/{payment_id}/confirm",
            "{}",
            200,
        ),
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
