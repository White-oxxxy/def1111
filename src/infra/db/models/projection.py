from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from src.infra.db.models.base import BaseModel, Int64, Timestamp


class ProjectionOffsetModel(BaseModel):
    __tablename__ = "projection_offsets"

    projection: Mapped[str] = mapped_column(primary_key=True)
    generation: Mapped[Int64] = mapped_column(primary_key=True)
    aggregate_id: Mapped[UUID] = mapped_column(
        ForeignKey("aggregate_streams.aggregate_id"),
        primary_key=True,
    )
    last_version: Mapped[Int64]
    updated_at: Mapped[Timestamp] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )

    __table_args__ = (CheckConstraint("last_version >= 0"),)


class InputProgressModel(BaseModel):
    __tablename__ = "input_progress"

    source_context: Mapped[str] = mapped_column(primary_key=True)
    partition_key: Mapped[str] = mapped_column(primary_key=True)
    consumer: Mapped[str] = mapped_column(primary_key=True)
    contiguous_position: Mapped[Int64]
    source_as_of: Mapped[Timestamp | None]
    updated_at: Mapped[Timestamp] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
    )
