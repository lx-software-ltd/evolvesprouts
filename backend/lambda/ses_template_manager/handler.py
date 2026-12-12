"""CloudFormation custom resource: upsert SES email templates from code."""

from __future__ import annotations

import time
from typing import Any, Mapping

from botocore.exceptions import ClientError

from app.services.aws_clients import get_ses_client
from app.templates.ses.booking_confirmation import (
    get_ses_template_definitions as booking_templates,
)
from app.templates.ses.intro_call_confirmation import (
    get_ses_template_definitions as intro_call_templates,
)
from app.templates.ses.contact_confirmation import (
    get_ses_template_definitions as contact_templates,
)
from app.templates.ses.invoice_email import (
    get_ses_template_definitions as invoice_templates,
)
from app.templates.ses.media_download_link import (
    get_ses_template_definitions as media_templates,
)
from app.utils.cfn_response import send_cfn_response
from app.utils.logging import configure_logging, get_logger
from app.utils.retry import run_with_retry

configure_logging()
logger = get_logger(__name__)

# SES template calls are limited to about one a second per account.
_CALL_INTERVAL_SECONDS = 1.0
# Stop early enough for the backoff and the CloudFormation response to finish.
# Without a response, CloudFormation waits an hour for the resource.
_RESERVED_MILLIS = 15_000


def _ses_call(operation: Any, payload: dict[str, str], deadline: Any) -> None:
    if deadline is not None and deadline() < _RESERVED_MILLIS:
        raise TimeoutError("SES template manager ran out of time")
    try:
        run_with_retry(
            operation,
            Template=payload,
            max_attempts=4,
            base_delay_seconds=1.0,
            max_delay_seconds=4.0,
            logger=logger,
            operation_name="ses_template_upsert",
        )
    finally:
        time.sleep(_CALL_INTERVAL_SECONDS)


def _upsert(client: Any, payload: dict[str, str], deadline: Any) -> str:
    try:
        _ses_call(client.update_template, payload, deadline)
        return "updated"
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "TemplateDoesNotExist":
            raise
    _ses_call(client.create_template, payload, deadline)
    return "created"


def lambda_handler(event: Mapping[str, Any], context: Any) -> dict[str, Any]:
    """Create, update, or delete SES templates based on bundled definitions."""
    request_type = str(event.get("RequestType", ""))
    physical_id = str(event.get("PhysicalResourceId") or "ses-templates")

    all_defs = (
        contact_templates()
        + media_templates()
        + booking_templates()
        + intro_call_templates()
        + invoice_templates()
    )
    names = [t["TemplateName"] for t in all_defs]

    if request_type == "Delete":
        logger.info(
            "Skipping SES template deletion (templates are retained for reuse)",
            extra={"templates": ",".join(names)},
        )
        data = {"templates": ",".join(names)}
        send_cfn_response(event, context, "SUCCESS", data, physical_id)
        return {"PhysicalResourceId": physical_id, "Data": data}

    deadline = getattr(context, "get_remaining_time_in_millis", None)
    try:
        client = get_ses_client()
        for tpl in all_defs:
            name = tpl["TemplateName"]
            payload = {
                "TemplateName": name,
                "SubjectPart": tpl["SubjectPart"],
                "HtmlPart": tpl["HtmlPart"],
                "TextPart": tpl["TextPart"],
            }
            outcome = _upsert(client, payload, deadline)
            logger.info("SES template %s", outcome, extra={"template": name})

        data = {"templates": ",".join(names)}
        physical_id = str(event.get("PhysicalResourceId") or "ses-templates")
        send_cfn_response(event, context, "SUCCESS", data, physical_id)
        return {"PhysicalResourceId": physical_id, "Data": data}
    except Exception:
        logger.exception("SES template manager failed")
        send_cfn_response(
            event,
            context,
            "FAILED",
            {"templates": ""},
            physical_id,
            "SES template manager failed",
        )
        return {"PhysicalResourceId": physical_id, "Data": {"templates": ""}}
