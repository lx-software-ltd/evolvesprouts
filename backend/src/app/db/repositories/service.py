"""Repository for service templates."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.db.models import (
    ConsultationDetails,
    EventDetails,
    Service,
    ServiceInstance,
    ServiceStatus,
    ServiceType,
    TrainingCourseDetails,
)
from app.db.repositories.base import BaseRepository, escape_like_pattern

ServiceDetails = TrainingCourseDetails | EventDetails | ConsultationDetails | None


class ServiceRepository(BaseRepository[Service]):
    """Repository for service CRUD and query operations."""

    def __init__(self, session: Session):
        super().__init__(session, Service)

    def get_by_service_key(self, service_key: str) -> Service | None:
        """Return a service by case-insensitive ``service_key``; None for blank input."""
        normalized = service_key.strip().lower()
        if not normalized:
            return None
        statement = select(Service).where(func.lower(Service.service_key) == normalized)
        return self._session.execute(statement).scalar_one_or_none()

    def list_services(
        self,
        *,
        limit: int,
        service_type: ServiceType | None = None,
        status: ServiceStatus | None = None,
        search: str | None = None,
        cursor_title: str | None = None,
        cursor_id: UUID | None = None,
    ) -> list[Service]:
        """List services with filters and stable cursor pagination (title asc, id asc)."""
        statement = select(Service).options(
            joinedload(Service.training_course_details),
            joinedload(Service.event_details),
            joinedload(Service.consultation_details),
            selectinload(Service.tags),
        )
        if service_type is not None:
            statement = statement.where(Service.service_type == service_type)
        if status is not None:
            statement = statement.where(Service.status == status)
        if search:
            escaped = escape_like_pattern(search.strip())
            pattern = f"%{escaped}%"
            statement = statement.where(
                or_(
                    Service.title.ilike(pattern, escape="\\"),
                    Service.description.ilike(pattern, escape="\\"),
                )
            )
        if cursor_title is not None and cursor_id is not None:
            statement = statement.where(
                or_(
                    Service.title > cursor_title,
                    and_(Service.title == cursor_title, Service.id > cursor_id),
                )
            )
        statement = statement.order_by(Service.title.asc(), Service.id.asc()).limit(
            limit
        )
        return list(self._session.execute(statement).unique().scalars().all())

    def count_services(
        self,
        *,
        service_type: ServiceType | None = None,
        status: ServiceStatus | None = None,
        search: str | None = None,
    ) -> int:
        """Return service count for current filter set."""
        statement = select(func.count(Service.id))
        if service_type is not None:
            statement = statement.where(Service.service_type == service_type)
        if status is not None:
            statement = statement.where(Service.status == status)
        if search:
            escaped = escape_like_pattern(search.strip())
            pattern = f"%{escaped}%"
            statement = statement.where(
                or_(
                    Service.title.ilike(pattern, escape="\\"),
                    Service.description.ilike(pattern, escape="\\"),
                )
            )
        count = self._session.execute(statement).scalar_one_or_none()
        return int(count or 0)

    def count_instances_by_service_ids(
        self, service_ids: list[UUID]
    ) -> dict[UUID, int]:
        """Return instance counts per service id (missing ids map to 0)."""
        if not service_ids:
            return {}
        statement = (
            select(ServiceInstance.service_id, func.count(ServiceInstance.id))
            .where(ServiceInstance.service_id.in_(service_ids))
            .group_by(ServiceInstance.service_id)
        )
        rows = self._session.execute(statement).all()
        counts = {service_id: 0 for service_id in service_ids}
        for sid, cnt in rows:
            counts[sid] = int(cnt)
        return counts

    def get_by_id_with_details(self, service_id: UUID) -> Service | None:
        """Return a service with type details, tags, assets, and instances."""
        statement = (
            select(Service)
            .where(Service.id == service_id)
            .options(
                joinedload(Service.training_course_details),
                joinedload(Service.event_details),
                joinedload(Service.consultation_details),
                selectinload(Service.tags),
                selectinload(Service.assets),
                selectinload(Service.instances),
            )
        )
        return self._session.execute(statement).scalar_one_or_none()

    def create_service(self, service: Service, type_details: ServiceDetails) -> Service:
        """Create a service and optional type-specific detail row."""
        self._session.add(service)
        self._session.flush()
        if type_details is not None:
            if isinstance(type_details, TrainingCourseDetails):
                service.training_course_details = type_details
            elif isinstance(type_details, EventDetails):
                service.event_details = type_details
            elif isinstance(type_details, ConsultationDetails):
                service.consultation_details = type_details
            self._session.add(type_details)
            self._session.flush()
        self._session.refresh(service)
        return service

    def update_service(self, service: Service) -> Service:
        """Update and refresh a service."""
        return self.update(service)
