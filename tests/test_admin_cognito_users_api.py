from __future__ import annotations

import json
from typing import Any, Self

import pytest

from app.api import admin_cognito_users
from app.exceptions import AuthorizationError, ServiceUnavailable
from app.services.aws_proxy import AwsProxyError


def _attrs(**values: str) -> list[dict[str, str]]:
    return [{"Name": key, "Value": value} for key, value in values.items()]


def _list_user(
    username: str,
    *,
    sub: str,
    email: str,
    name: str = "",
    status: str = "CONFIRMED",
    enabled: bool = True,
) -> dict[str, Any]:
    attributes = {"sub": sub, "email": email, "email_verified": "true"}
    if name:
        attributes["name"] = name
    return {
        "Username": username,
        "Attributes": _attrs(**attributes),
        "UserStatus": status,
        "Enabled": enabled,
        "UserCreateDate": "2026-01-01T00:00:00+00:00",
        "UserLastModifiedDate": "2026-01-02T00:00:00+00:00",
    }


def _admin_user(
    username: str, *, sub: str, email: str, name: str = "Ada"
) -> dict[str, Any]:
    return {
        "Username": username,
        "UserAttributes": _attrs(
            sub=sub,
            email=email,
            name=name,
            email_verified="true",
        ),
        "UserStatus": "CONFIRMED",
        "Enabled": True,
        "UserCreateDate": "2026-01-01T00:00:00+00:00",
        "UserLastModifiedDate": "2026-01-02T00:00:00+00:00",
    }


@pytest.fixture
def cognito_env(monkeypatch: Any) -> None:
    monkeypatch.setenv("COGNITO_USER_POOL_ID", "pool-1")
    monkeypatch.setenv("ADMIN_GROUP", "admin")
    monkeypatch.setenv("INSTRUCTOR_GROUP", "instructor")


def test_handle_rejects_unknown_path(
    api_gateway_event: Any,
    admin_identity: dict[str, str],
) -> None:
    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="GET",
            path="/v1/admin/users",
            authorizer_context=admin_identity,
        ),
        "GET",
        "/v1/admin/users",
    )
    assert response["statusCode"] == 404


def test_handle_rejects_non_get_on_collection(
    api_gateway_event: Any,
    admin_identity: dict[str, str],
) -> None:
    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="PUT",
            path="/v1/admin/cognito-users",
            authorizer_context=admin_identity,
        ),
        "PUT",
        "/v1/admin/cognito-users",
    )
    assert response["statusCode"] == 405


def test_list_maps_users_and_staff_groups(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []

    def fake_invoke(
        _service: str, action: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        calls.append((action, params))
        if action == "list_users":
            return {
                "Users": [
                    _list_user(
                        "ada@example.com",
                        sub="sub-ada",
                        email="ada@example.com",
                        name="Ada",
                    ),
                    _list_user(
                        "pat@example.com", sub="sub-pat", email="pat@example.com"
                    ),
                ]
            }
        if action == "list_users_in_group":
            group = params["GroupName"]
            if group == "admin":
                return {"Users": [{"Username": "ada@example.com"}]}
            return {"Users": []}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="GET",
            path="/v1/admin/cognito-users",
            authorizer_context=admin_identity,
        ),
        "GET",
        "/v1/admin/cognito-users",
    )
    assert response["statusCode"] == 200
    payload = json.loads(response["body"])
    assert payload["next_cursor"] is None
    assert [row["username"] for row in payload["items"]] == [
        "ada@example.com",
        "pat@example.com",
    ]
    assert payload["items"][0]["groups"] == ["admin"]
    assert payload["items"][1]["groups"] == []
    assert payload["items"][0]["name"] == "Ada"
    assert any(
        action == "list_users" and "Filter" not in params for action, params in calls
    )


def test_list_normalizes_proxy_datetime_strings(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    def fake_invoke(
        _service: str, action: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "list_users":
            row = _list_user(
                "ada@example.com",
                sub="sub-ada",
                email="ada@example.com",
                name="Ada",
            )
            row["UserCreateDate"] = "2026-01-01 00:00:00+00:00"
            row["UserLastModifiedDate"] = "2026-01-02 12:30:00.123456+00:00"
            return {"Users": [row]}
        if action == "list_users_in_group":
            return {"Users": []}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="GET",
            path="/v1/admin/cognito-users",
            authorizer_context=admin_identity,
        ),
        "GET",
        "/v1/admin/cognito-users",
    )
    assert response["statusCode"] == 200
    payload = json.loads(response["body"])
    assert payload["items"][0]["created_at"] == "2026-01-01T00:00:00+00:00"
    assert payload["items"][0]["updated_at"] == "2026-01-02T12:30:00.123456+00:00"


def test_list_uses_email_filter(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    seen: list[dict[str, Any]] = []

    def fake_invoke(
        _service: str, action: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "list_users":
            seen.append(params)
            return {"Users": []}
        if action == "list_users_in_group":
            return {"Users": []}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="GET",
            path="/v1/admin/cognito-users",
            query_params={"email": "ada@example.com", "name": "Ada"},
            authorizer_context=admin_identity,
        ),
        "GET",
        "/v1/admin/cognito-users",
    )
    assert response["statusCode"] == 200
    assert seen[0]["Filter"] == 'email = "ada@example.com"'


def test_create_user_adds_group(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    actions: list[str] = []

    def fake_invoke(
        _service: str, action: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        actions.append(action)
        if action == "admin_create_user":
            assert params["Username"] == "ada@example.com"
            assert params["MessageAction"] == "SUPPRESS"
            assert params["TemporaryPassword"].endswith("Aa1!")
            return {}
        if action == "admin_add_user_to_group":
            assert params["GroupName"] == "manager"
            return {}
        if action == "admin_get_user":
            return _admin_user(
                "ada@example.com", sub="sub-ada", email="ada@example.com"
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": [{"GroupName": "manager"}]}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="POST",
            path="/v1/admin/cognito-users",
            body=json.dumps(
                {"email": "Ada@example.com", "name": "Ada", "group": "manager"}
            ),
            authorizer_context=admin_identity,
        ),
        "POST",
        "/v1/admin/cognito-users",
    )
    assert response["statusCode"] == 201
    payload = json.loads(response["body"])
    assert payload["username"] == "ada@example.com"
    assert payload["groups"] == ["manager"]
    assert actions[:2] == ["admin_create_user", "admin_add_user_to_group"]


def test_create_duplicate_email_returns_409(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_create_user":
            raise AwsProxyError("UsernameExistsException", "exists")
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    with pytest.raises(admin_cognito_users.ConflictError) as exc:
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="POST",
                path="/v1/admin/cognito-users",
                body=json.dumps({"email": "ada@example.com"}),
                authorizer_context=admin_identity,
            ),
            "POST",
            "/v1/admin/cognito-users",
        )
    assert exc.value.status_code == 409
    assert exc.value.to_dict()["field"] == "email"


def test_patch_updates_attributes_and_group(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    actions: list[tuple[str, dict[str, Any]]] = []

    def fake_invoke(
        _service: str, action: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        actions.append((action, params))
        if action == "admin_get_user":
            return _admin_user(
                "ada@example.com", sub="sub-ada", email="ada@example.com"
            )
        if action == "admin_list_groups_for_user":
            if any(name == "admin_add_user_to_group" for name, _ in actions):
                return {"Groups": [{"GroupName": "instructor"}]}
            return {"Groups": [{"GroupName": "admin"}]}
        if action in {
            "admin_update_user_attributes",
            "admin_remove_user_from_group",
            "admin_add_user_to_group",
        }:
            return {}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)
    monkeypatch.setattr(
        "app.api.admin_cognito_users.record_group_change", lambda **_kwargs: None
    )

    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="PATCH",
            path="/v1/admin/cognito-users/ada@example.com",
            body=json.dumps({"name": "Ada Lovelace", "group": "instructor"}),
            authorizer_context=admin_identity,
        ),
        "PATCH",
        "/v1/admin/cognito-users/ada@example.com",
    )
    assert response["statusCode"] == 200
    invoked = [action for action, _ in actions]
    assert "admin_update_user_attributes" in invoked
    assert "admin_remove_user_from_group" in invoked
    assert "admin_add_user_to_group" in invoked


def test_manager_cannot_change_a_group_above_their_own(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    actions: list[str] = []

    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        actions.append(action)
        if action == "admin_get_user":
            return _admin_user(
                "ada@example.com", sub="sub-ada", email="ada@example.com"
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": [{"GroupName": "admin"}]}
        if action == "admin_create_user":
            return {}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)
    manager = {**admin_identity, "userSub": "manager-sub", "groups": "manager"}
    with pytest.raises(AuthorizationError, match="above your own"):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="PATCH",
                path="/v1/admin/cognito-users/ada@example.com",
                body=json.dumps({"group": "instructor"}),
                authorizer_context=manager,
            ),
            "PATCH",
            "/v1/admin/cognito-users/ada@example.com",
        )
    with pytest.raises(AuthorizationError, match="above your own"):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="POST",
                path="/v1/admin/cognito-users",
                body=json.dumps({"email": "ada@example.com", "group": "admin"}),
                authorizer_context=manager,
            ),
            "POST",
            "/v1/admin/cognito-users",
        )
    assert "admin_remove_user_from_group" not in actions
    assert "admin_add_user_to_group" not in actions
    assert "admin_create_user" not in actions


def test_remove_someone_elses_staff_group(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    actions: list[str] = []

    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        actions.append(action)
        if action == "admin_get_user":
            return _admin_user(
                "ada@example.com", sub="sub-ada", email="ada@example.com"
            )
        if action == "admin_list_groups_for_user":
            if "admin_remove_user_from_group" in actions:
                return {"Groups": []}
            return {"Groups": [{"GroupName": "manager"}]}
        if action == "admin_remove_user_from_group":
            return {}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)
    monkeypatch.setattr(
        "app.api.admin_cognito_users.record_group_change", lambda **_kwargs: None
    )
    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="PATCH",
            path="/v1/admin/cognito-users/ada@example.com",
            body=json.dumps({"group": None}),
            authorizer_context=admin_identity,
        ),
        "PATCH",
        "/v1/admin/cognito-users/ada@example.com",
    )
    assert response["statusCode"] == 200
    assert "admin_remove_user_from_group" in actions
    assert "admin_add_user_to_group" not in actions


def test_group_audit_failure_restores_the_previous_group(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    actions: list[str] = []

    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        actions.append(action)
        if action == "admin_get_user":
            return _admin_user(
                "ada@example.com", sub="sub-ada", email="ada@example.com"
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": [{"GroupName": "manager"}]}
        if action in {"admin_remove_user_from_group", "admin_add_user_to_group"}:
            return {}
        raise AssertionError(action)

    def _fail(**_kwargs: Any) -> None:
        revert = _kwargs.get("revert")
        if revert is not None:
            revert()
        raise ServiceUnavailable("Could not record the group change")

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)
    monkeypatch.setattr("app.api.admin_cognito_users.record_group_change", _fail)
    with pytest.raises(ServiceUnavailable, match="group change"):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="PATCH",
                path="/v1/admin/cognito-users/ada@example.com",
                body=json.dumps({"group": "instructor"}),
                authorizer_context=admin_identity,
            ),
            "PATCH",
            "/v1/admin/cognito-users/ada@example.com",
        )
    assert actions.count("admin_remove_user_from_group") == 2
    assert "admin_add_user_to_group" in actions


def test_group_audit_failure_restores_every_previous_staff_group(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    removed: list[str] = []
    added: list[str] = []

    def fake_invoke(
        _service: str, action: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_get_user":
            return _admin_user(
                "ada@example.com", sub="sub-ada", email="ada@example.com"
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": [{"GroupName": "admin"}, {"GroupName": "manager"}]}
        if action == "admin_remove_user_from_group":
            removed.append(str(params["GroupName"]))
            return {}
        if action == "admin_add_user_to_group":
            added.append(str(params["GroupName"]))
            return {}
        raise AssertionError(action)

    def _fail(**kwargs: Any) -> None:
        revert = kwargs.get("revert")
        if revert is not None:
            revert()
        raise ServiceUnavailable("Could not record the group change")

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)
    monkeypatch.setattr("app.api.admin_cognito_users.record_group_change", _fail)
    with pytest.raises(ServiceUnavailable, match="group change"):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="PATCH",
                path="/v1/admin/cognito-users/ada@example.com",
                body=json.dumps({"group": "instructor"}),
                authorizer_context=admin_identity,
            ),
            "PATCH",
            "/v1/admin/cognito-users/ada@example.com",
        )
    assert removed.count("admin") == 1
    assert removed.count("manager") == 1
    assert removed.count("instructor") == 1
    assert added.count("instructor") == 1
    assert added.count("admin") == 1
    assert added.count("manager") == 1


def test_group_replace_leaves_a_federated_group(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    removed: list[str] = []
    added: list[str] = []

    def fake_invoke(
        _service: str, action: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_get_user":
            return _admin_user(
                "ada@example.com", sub="sub-ada", email="ada@example.com"
            )
        if action == "admin_list_groups_for_user":
            return {
                "Groups": [
                    {"GroupName": "admin"},
                    {"GroupName": "federation_Google"},
                ]
            }
        if action == "admin_remove_user_from_group":
            removed.append(str(params["GroupName"]))
            return {}
        if action == "admin_add_user_to_group":
            added.append(str(params["GroupName"]))
            return {}
        raise AssertionError(action)

    def _fail(**kwargs: Any) -> None:
        revert = kwargs.get("revert")
        if revert is not None:
            revert()
        raise ServiceUnavailable("Could not record the group change")

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)
    monkeypatch.setattr("app.api.admin_cognito_users.record_group_change", _fail)
    with pytest.raises(ServiceUnavailable, match="group change"):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="PATCH",
                path="/v1/admin/cognito-users/ada@example.com",
                body=json.dumps({"group": "instructor"}),
                authorizer_context=admin_identity,
            ),
            "PATCH",
            "/v1/admin/cognito-users/ada@example.com",
        )
    assert "federation_Google" not in removed
    assert "federation_Google" not in added
    assert removed == ["admin", "instructor"]
    assert added == ["instructor", "admin"]


def _closed_audit(monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy.exc import SQLAlchemyError

    class _Session:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_args: object) -> bool:
            return False

        def commit(self) -> None:
            raise SQLAlchemyError("down")

    class _Audit:
        def __init__(self, _session: object) -> None:
            return None

        def log_custom(self, **_kwargs: object) -> None:
            return None

    monkeypatch.setattr("app.access.group_audit.Session", lambda _engine: _Session())
    monkeypatch.setattr("app.access.group_audit.get_engine", lambda: object())
    monkeypatch.setattr("app.access.group_audit.AuditService", _Audit)
    monkeypatch.setattr(
        "app.access.group_audit.set_audit_context", lambda *_a, **_k: None
    )


def test_failed_rollback_logs_the_target_and_returns_503(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from app.access.group_audit import record_group_change

    _closed_audit(monkeypatch)

    def revert() -> None:
        raise AwsProxyError("ServiceException", "down")

    with (
        caplog.at_level("ERROR"),
        pytest.raises(ServiceUnavailable, match="could not be undone") as raised,
    ):
        record_group_change(
            actor_sub="actor",
            target_sub="target-sub",
            previous_group="admin",
            next_group="instructor",
            request_id="req",
            revert=revert,
        )
    assert raised.value.status_code == 503
    assert isinstance(raised.value.__cause__, AwsProxyError)
    assert "access_integrity" in caplog.text
    assert "target_sub=target-sub" in caplog.text
    assert "previous_group=admin" in caplog.text
    assert "next_group=instructor" in caplog.text
    assert "down" not in caplog.text


def test_failed_rollback_hides_an_app_error_behind_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.access.group_audit import record_group_change

    _closed_audit(monkeypatch)

    def revert() -> None:
        raise AuthorizationError("Admin access is required")

    with pytest.raises(ServiceUnavailable, match="could not be undone") as raised:
        record_group_change(
            actor_sub="actor",
            target_sub="target-sub",
            previous_group="manager",
            next_group="instructor",
            request_id="req",
            revert=revert,
        )
    assert raised.value.status_code == 503
    assert isinstance(raised.value.__cause__, AuthorizationError)


def test_cannot_remove_own_staff_group(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_get_user":
            return _admin_user(
                "admin@example.com",
                sub=admin_identity["userSub"],
                email="admin@example.com",
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": [{"GroupName": "admin"}]}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)
    with pytest.raises(admin_cognito_users.ValidationError, match="your own user"):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="PATCH",
                path="/v1/admin/cognito-users/admin@example.com",
                body=json.dumps({"group": None}),
                authorizer_context=admin_identity,
            ),
            "PATCH",
            "/v1/admin/cognito-users/admin@example.com",
        )


def test_cannot_change_own_group(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_get_user":
            return _admin_user(
                "admin@example.com",
                sub=admin_identity["userSub"],
                email="admin@example.com",
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": [{"GroupName": "admin"}]}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    with pytest.raises(admin_cognito_users.ValidationError, match="your own user"):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="PATCH",
                path="/v1/admin/cognito-users/admin@example.com",
                body=json.dumps({"group": "manager"}),
                authorizer_context=admin_identity,
            ),
            "PATCH",
            "/v1/admin/cognito-users/admin@example.com",
        )


def test_self_name_edit_succeeds(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_get_user":
            return _admin_user(
                "admin@example.com",
                sub=admin_identity["userSub"],
                email="admin@example.com",
                name="Before",
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": [{"GroupName": "admin"}]}
        if action == "admin_update_user_attributes":
            return {}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)
    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="PATCH",
            path="/v1/admin/cognito-users/admin@example.com",
            body=json.dumps({"name": "After"}),
            authorizer_context=admin_identity,
        ),
        "PATCH",
        "/v1/admin/cognito-users/admin@example.com",
    )
    assert response["statusCode"] == 200


def test_cannot_disable_self(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_get_user":
            return _admin_user(
                "admin@example.com",
                sub=admin_identity["userSub"],
                email="admin@example.com",
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": [{"GroupName": "admin"}]}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    with pytest.raises(admin_cognito_users.ValidationError, match="your own user"):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="PATCH",
                path="/v1/admin/cognito-users/admin@example.com",
                body=json.dumps({"enabled": False}),
                authorizer_context=admin_identity,
            ),
            "PATCH",
            "/v1/admin/cognito-users/admin@example.com",
        )


def test_cannot_delete_self(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_get_user":
            return _admin_user(
                "admin@example.com",
                sub=admin_identity["userSub"],
                email="admin@example.com",
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": [{"GroupName": "admin"}]}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    with pytest.raises(admin_cognito_users.ValidationError, match="your own user"):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="DELETE",
                path="/v1/admin/cognito-users/admin@example.com",
                authorizer_context=admin_identity,
            ),
            "DELETE",
            "/v1/admin/cognito-users/admin@example.com",
        )


def test_delete_user(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    def fake_invoke(
        _service: str, action: str, params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_get_user":
            return _admin_user(
                "ada@example.com", sub="sub-ada", email="ada@example.com"
            )
        if action == "admin_list_groups_for_user":
            return {"Groups": []}
        if action == "admin_delete_user":
            assert params["Username"] == "ada@example.com"
            return {}
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    response = admin_cognito_users.handle_admin_cognito_users_request(
        api_gateway_event(
            method="DELETE",
            path="/v1/admin/cognito-users/ada@example.com",
            authorizer_context=admin_identity,
        ),
        "DELETE",
        "/v1/admin/cognito-users/ada@example.com",
    )
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == {
        "deleted": True,
        "username": "ada@example.com",
    }


def test_get_missing_user(
    monkeypatch: Any,
    api_gateway_event: Any,
    admin_identity: dict[str, str],
    cognito_env: None,
) -> None:
    def fake_invoke(
        _service: str, action: str, _params: dict[str, Any]
    ) -> dict[str, Any]:
        if action == "admin_get_user":
            raise AwsProxyError("UserNotFoundException", "missing")
        raise AssertionError(action)

    monkeypatch.setattr(admin_cognito_users.aws_proxy, "invoke", fake_invoke)

    with pytest.raises(admin_cognito_users.NotFoundError):
        admin_cognito_users.handle_admin_cognito_users_request(
            api_gateway_event(
                method="GET",
                path="/v1/admin/cognito-users/missing",
                authorizer_context=admin_identity,
            ),
            "GET",
            "/v1/admin/cognito-users/missing",
        )
