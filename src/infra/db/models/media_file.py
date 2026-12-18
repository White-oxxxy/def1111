from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Index,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.infra.db.models.base import BaseModel, Int64, Timestamp


class MediaFileModel(BaseModel):
    __tablename__ = "media_files"

    file_id: Mapped[UUID] = mapped_column(primary_key=True)
    capture_id: Mapped[UUID | None]
    guild_id: Mapped[str]
    message_id: Mapped[str | None]
    source: Mapped[str | None]
    media_id: Mapped[str | None]
    object_key: Mapped[str] = mapped_column(unique=True)
    content_type: Mapped[str]
    size_bytes: Mapped[Int64 | None]
    checksum: Mapped[str | None]
    status: Mapped[str]
    attempts: Mapped[Int64] = mapped_column(server_default="0")
    next_attempt_at: Mapped[Timestamp | None]
    lease_until: Mapped[Timestamp | None]
    lease_token: Mapped[UUID | None]
    last_error_code: Mapped[str | None]
    created_at: Mapped[Timestamp] = mapped_column(server_default=func.now())
    deleted_at: Mapped[Timestamp | None]

    __table_args__ = (
        CheckConstraint("size_bytes >= 0"),
        Index("ix_media_files_status", "status", "created_at"),
        UniqueConstraint("capture_id", name="uq_media_files_capture_id"),
        Index("ix_media_files_pending", "status", "next_attempt_at", "file_id"),
        Index("ix_media_files_processing", "status", "lease_until", "file_id"),
    )
