"""Editable scope grants for Manager, Instructor, and User."""

from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AccessGroup(Base):
    """A role column on the Permissions grid."""

    __tablename__ = "access_groups"

    name: Mapped[str] = mapped_column(Text(), primary_key=True)
    label: Mapped[str] = mapped_column(Text(), nullable=False)
    rank: Mapped[int] = mapped_column(Integer(), nullable=False)
    editable: Mapped[bool] = mapped_column(Boolean(), nullable=False)


class AccessScope(Base):
    """One capability row."""

    __tablename__ = "access_scopes"

    key: Mapped[str] = mapped_column(Text(), primary_key=True)
    label: Mapped[str] = mapped_column(Text(), nullable=False)
    description: Mapped[str] = mapped_column(Text(), nullable=False)
    door: Mapped[str] = mapped_column(Text(), nullable=False)
    kind: Mapped[str] = mapped_column(Text(), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer(), nullable=False)


class AccessGroupScope(Base):
    """A ticked cell for an editable group. Admin is not stored."""

    __tablename__ = "access_group_scopes"

    group_name: Mapped[str] = mapped_column(
        Text(),
        ForeignKey("access_groups.name", ondelete="CASCADE"),
        primary_key=True,
    )
    scope_key: Mapped[str] = mapped_column(
        Text(),
        ForeignKey("access_scopes.key", ondelete="CASCADE"),
        primary_key=True,
    )
