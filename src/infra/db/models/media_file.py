from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Index,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.infra.db.models.base import BaseModel, Int64, Timestamp


class MediaFileModel(BaseModel):
    __tablename__ = "media_files"

    file_id: Mapped[UUID] = mapped_column(primary_key=True)
    guild_id: Mapped[str]
    object_key: Mapped[str] = mapped_column(unique=True)
    content_type: Mapped[str]
    size_bytes: Mapped[Int64 | None]
    checksum: Mapped[str | None]
    status: Mapped[str]
    created_at: Mapped[Timestamp] = mapped_column(server_default=func.now())
    deleted_at: Mapped[Timestamp | None]

    __table_args__ = (
        CheckConstraint("size_bytes >= 0"),
        Index("ix_media_files_status", "status", "created_at"),
    )
