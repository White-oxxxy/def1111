from src.application.ports.readers.message_feed.read_model import (
    MessageMedia,
    MessageReadModel,
)
from src.infra.convertors.message import MessageDocumentConvertor


def test_deleted_content_is_hidden_on_write_and_read() -> None:
    convertor = MessageDocumentConvertor()
    message = MessageReadModel(
        guild_discord_id="11",
        channel_discord_id="22",
        message_discord_id="33",
        aggregate_version=1,
        sent_at=None,
        text="sensitive",
        media=(MessageMedia(media_discord_id="44", source="attachment", kind="gif"),),
    )
    stale = convertor.to_document(message)
    assert convertor.from_document(stale) == message
    stale["deleted"] = True
    restored = convertor.from_document(stale)
    assert restored.deleted and restored.media is None and restored.text is None

    message.deleted = True
    document = convertor.to_document(message)
    assert document["text"] is None and document["media"] is None
    assert message.text == "sensitive" and message.media is not None
