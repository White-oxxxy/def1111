from dataclasses import dataclass

from src.application.ports.readers.media_gallery.read_model import GalleryCursor
from src.application.ports.readers.query import PeriodQuery, validate_limit
from src.domain.values.message.media import MessageMediaKind


@dataclass(frozen=True, slots=True, kw_only=True)
class MediaGalleryQuery(PeriodQuery):
    author_id: str | None = None
    kind: MessageMediaKind | None = None
    limit: int = 50
    after: GalleryCursor | None = None

    def __post_init__(self) -> None:
        PeriodQuery.__post_init__(self)
        validate_limit(self.limit)
