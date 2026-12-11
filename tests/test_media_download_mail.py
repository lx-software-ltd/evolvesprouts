"""The free-guide mail retries a throttled SES call."""

from __future__ import annotations

from botocore.exceptions import ClientError

from app.templates.ses.media_download_link import dispatch_media_download_email


def test_guide_mail_retries_throttling(monkeypatch) -> None:
    monkeypatch.setenv("DEPLOYMENT_STAGE", "production")
    monkeypatch.setenv("CONFIRMATION_EMAIL_FROM_ADDRESS", "hello@example.com")
    calls = {"n": 0}

    class _Ses:
        def send_raw_email(self, **_kwargs: object) -> dict[str, str]:
            calls["n"] += 1
            if calls["n"] < 2:
                raise ClientError(
                    {"Error": {"Code": "Throttling", "Message": "slow"}},
                    "SendRawEmail",
                )
            return {"MessageId": "ok"}

    monkeypatch.setattr("app.services.email.get_ses_client", lambda: _Ses())
    monkeypatch.setattr("app.utils.retry.time.sleep", lambda *_a, **_k: None)
    dispatch_media_download_email(
        first_name="Pat",
        email="pat@example.com",
        media_name="Guide",
        download_url="https://example.com/guide",
        locale="en",
    )
    assert calls["n"] == 2
