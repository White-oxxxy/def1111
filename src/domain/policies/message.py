from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from src.domain.values.message.base import MessageContentValue

if TYPE_CHECKING:
    from src.domain.aggregates.message.base import MessageAggregate


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageContentUpdate:
    text: bool
    media: bool


class MessageContentUpdatePolicy:
    @staticmethod
    def select(
        message: MessageAggregate,
        content: MessageContentValue | None,
        content_at: datetime,
    ) -> MessageContentUpdate | None:
        if message.deleted_at is not None or content is None:
            return None

        text = content.text is not None and (
            message.text_updated_at is None or content_at > message.text_updated_at
        )
        media = content.media is not None and (
            message.media_updated_at is None or content_at > message.media_updated_at
        )

        if not (text or media):
            return None

        return MessageContentUpdate(text=text, media=media)
