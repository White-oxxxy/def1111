from src.application.ports.media_storage.reference import MediaReference
from src.application.ports.readers.media_gallery.read_model import (
    GalleryItem,
    MessageGallery,
)
from src.application.ports.readers.message_feed.read_model import MessageReadModel


class MessageGalleryConvertor:
    @staticmethod
    def from_message(message: MessageReadModel) -> MessageGallery:
        media = None

        if not message.deleted and message.media is not None:
            media = tuple(
                GalleryItem(
                    file_id=MediaReference(
                        guild_id=message.guild_discord_id,
                        message_id=message.message_discord_id,
                        source=item.source,
                        media_id=item.media_discord_id,
                    ).file_id,
                    media_id=item.media_discord_id,
                    source=item.source,
                    kind=item.kind,
                )
                for item in message.media
            )

        return MessageGallery(
            guild_id=message.guild_discord_id,
            channel_id=message.channel_discord_id,
            message_id=message.message_discord_id,
            author_id=message.author_discord_id,
            sent_at=message.sent_at,
            deleted=message.deleted,
            media=media,
        )
