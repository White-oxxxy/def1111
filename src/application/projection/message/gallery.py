from uuid import UUID

from adaptix import P
from adaptix.conversion import impl_converter, link, link_function

from src.application.ports.media_storage.reference import MediaReference
from src.application.ports.readers.media_gallery.read_model import (
    GalleryItem,
    MessageGallery,
)
from src.application.ports.readers.message_feed.read_model import (
    MessageMedia,
    MessageReadModel,
)
from src.application.projection.message.policy import MessageVisibilityPolicy


@impl_converter(
    recipe=[
        link(P.media_discord_id, P.media_id),
        link(P.source, P.source, coercer=str),
        link(P.kind, P.kind, coercer=str),
    ]
)
def _gallery_item(item: MessageMedia, file_id: UUID) -> GalleryItem: ...


def _gallery_media(message: MessageReadModel) -> tuple[GalleryItem, ...] | None:
    media = MessageVisibilityPolicy.redact(message).media
    if media is None:
        return None

    return tuple(
        _gallery_item(
            item,
            MediaReference(
                guild_id=message.guild_discord_id,
                message_id=message.message_discord_id,
                source=item.source,
                media_id=item.media_discord_id,
            ).file_id,
        )
        for item in media
    )


class MessageGalleryConvertor:
    @staticmethod
    @impl_converter(
        recipe=[
            link(P.guild_discord_id, P.guild_id),
            link(P.channel_discord_id, P.channel_id),
            link(P.message_discord_id, P.message_id),
            link(P.author_discord_id, P.author_id),
            link_function(_gallery_media, P.media),
        ]
    )
    def from_message(message: MessageReadModel) -> MessageGallery: ...
