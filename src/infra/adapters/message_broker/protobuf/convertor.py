from functools import cache
from pathlib import Path
from typing import Any

from google.protobuf import timestamp_pb2
from google.protobuf.descriptor_pb2 import FileDescriptorSet
from google.protobuf.descriptor_pool import DescriptorPool
from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.message import Message
from google.protobuf.message_factory import GetMessageClass

from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.convertor import (
    IntegrationEventConvertor,
)


class ProtobufEventConvertor:
    @staticmethod
    @cache
    def _pool() -> DescriptorPool:
        pool = DescriptorPool()
        pool.AddSerializedFile(timestamp_pb2.DESCRIPTOR.serialized_pb)
        descriptors = FileDescriptorSet.FromString(
            Path(__file__).with_name("events.pb").read_bytes()
        )

        for descriptor in descriptors.file:
            pool.Add(descriptor)

        return pool

    @staticmethod
    def message_type(
        event_type: type[BaseIntegrationEvent], version: int
    ) -> type[Message]:
        name = f"discord.events.v{version}.{event_type.__name__}"
        descriptor = ProtobufEventConvertor._pool().FindMessageTypeByName(name)

        return GetMessageClass(descriptor)

    @staticmethod
    def to_message(event: BaseIntegrationEvent) -> Message:
        message_type = ProtobufEventConvertor.message_type(
            type(event), event.event_version
        )
        data = IntegrationEventConvertor.to_dict(event)
        content = data.get("content")

        if isinstance(content, dict) and content.get("media") is not None:
            content["media"] = {"items": content["media"]}

        return ParseDict(data, message_type())

    @staticmethod
    def to_dict(message: Message) -> dict[str, Any]:
        data = MessageToDict(
            message,
            preserving_proto_field_name=True,
            always_print_fields_with_no_presence=True,
        )

        for field in ("aggregate_version", "size_bytes", "stream_position"):
            if field in data:
                data[field] = int(data[field])

        content = data.get("content")

        if content is not None and "media" in content:
            content["media"] = content["media"]["items"]

        if message.DESCRIPTOR.name in (
            "VoicePresenceDiscoveredIntegrationEvent",
            "VoicePresenceReconciledIntegrationEvent",
        ):
            data.setdefault("channel_discord_id", None)

        return data
