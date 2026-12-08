"""Stored responses for partner billing write retries."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey, Integer, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TIMESTAMP

from app.db.base import Base


class PartnerBillingIdempotency(Base):
    """One stored response for an API token and ``Idempotency-Key``."""

    __tablename__ = "partner_billing_idempotency"
    __table_args__ = (
        UniqueConstraint(
            "api_key_id",
            "idempotency_key",
            name="partner_billing_idempotency_key_uq",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    api_key_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("api_keys.id", ondelete="CASCADE"),
        nullable=False,
    )
    idempotency_key: Mapped[str] = mapped_column(Text(), nullable=False)
    request_hash: Mapped[str] = mapped_column(Text(), nullable=False)
    response_status: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    response_body: Mapped[str | None] = mapped_column(Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )
