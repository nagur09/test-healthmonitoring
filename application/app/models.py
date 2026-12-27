
"""Durable SQLAlchemy records: services and health-check jobs."""

from datetime import datetime, timezone
from uuid import uuid4

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class Service(db.Model):
    __tablename__ = "services"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    url = db.Column(db.String(2048), nullable=False, unique=True)
    description = db.Column(db.String(500))
    enabled = db.Column(db.Boolean, nullable=False, default=True)

    # Soft deletion: archived services are hidden from active monitoring.
    is_archived = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default="false"
    )

    # Automatic monitoring configuration.
    check_interval_minutes = db.Column(
        db.Integer,
        nullable=False,
        default=5,
        server_default="5"
    )

    # Existing services will initially have NULL here.
    # The scheduler will treat them as due for their first check.
    next_check_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
        default=utcnow
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow
    )

    jobs = db.relationship("MonitoringJob", back_populates="service")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "url": self.url,
            "description": self.description,
            "enabled": self.enabled,
            "is_archived": self.is_archived,
            "check_interval_minutes": self.check_interval_minutes,
            "next_check_at": (
                self.next_check_at.isoformat()
                if self.next_check_at else None
            ),
            "created_at": self.created_at.isoformat(),
        }


class MonitoringJob(db.Model):
    __tablename__ = "monitoring_jobs"

    id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid4())
    )

    service_id = db.Column(
        db.Integer,
        db.ForeignKey("services.id"),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="queued"
    )

    http_status = db.Column(db.Integer)
    response_time_ms = db.Column(db.Float)
    error_message = db.Column(db.String(1000))

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow
    )

    started_at = db.Column(db.DateTime(timezone=True))
    finished_at = db.Column(db.DateTime(timezone=True))

    service = db.relationship("Service", back_populates="jobs")

    def to_dict(self):
        return {
            "id": self.id,
            "service_id": self.service_id,
            "service_name": self.service.name if self.service else None,
            "status": self.status,
            "http_status": self.http_status,
            "response_time_ms": self.response_time_ms,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat(),
            "started_at": (
                self.started_at.isoformat() if self.started_at else None
            ),
            "finished_at": (
                self.finished_at.isoformat() if self.finished_at else None
            ),
        }


class TaskOutbox(db.Model):
    """Durable queue of Celery tasks waiting to be published to Redis."""

    __tablename__ = "task_outbox"

    id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid4())
    )

    task_name = db.Column(db.String(200), nullable=False)
    task_id = db.Column(db.String(36), nullable=False, unique=True)
    payload = db.Column(db.JSON, nullable=False)
    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending",
        server_default="pending"
    )
    attempts = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0"
    )
    locked_until = db.Column(db.DateTime(timezone=True), nullable=True)
    published_at = db.Column(db.DateTime(timezone=True), nullable=True)
    last_error = db.Column(db.String(1000), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utcnow
    )

    __table_args__ = (
        db.Index(
            "ix_task_outbox_status_locked_until",
            "status",
            "locked_until"
        ),
    )
