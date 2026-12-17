from dataclasses import fields
from datetime import UTC, datetime
from operator import attrgetter
from typing import cast
from uuid import UUID

from adaptix import Chain, ExtraForbid, Retort, dumper, loader, name_mapping, validator

from src.domain.event.base import DomainEvent
from src.domain.event_store.base import DomainEventTypeMap
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.entity import EntityIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue, MessageTextValue
from src.domain.values.message.media import (
    MediaContentTypeValue,
    MediaDiscordIdValue,
    MediaFilenameDiscordValue,
    MediaUrlValue,
)
from src.domain.values.reaction.base import ReactionKeyValue
from src.domain.values.stage.base import (
    StageInstanceDiscordIdValue,
    StageInstanceTopicNameValue,
)
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.webhook import WebhookDiscordIdValue
from src.infra.db.exception import (
    DomainEventConversionException,
    ModelConversionException,
)
from src.infra.db.models.event_store import DomainEventModel


def _string(value: object) -> str:
    if not isinstance(value, str):
        raise ModelConversionException()

    return value


def _utc(value: datetime) -> str:
    if value.utcoffset() is None:
        raise ModelConversionException()

    return value.astimezone(UTC).isoformat()


def _ordered_reactions(
    reactions: frozenset[ReactionKeyValue],
) -> list[ReactionKeyValue]:
    return sorted(
        reactions,
        key=attrgetter(
            "user_discord_id.value",
            "emoji_key.kind",
            "emoji_key.value",
            "reaction_type",
        ),
    )


_STRING_VALUES = (
    ChannelDiscordIdValue,
    GuildDiscordIdValue,
    MediaContentTypeValue,
    MediaDiscordIdValue,
    MediaFilenameDiscordValue,
    MediaUrlValue,
    MessageDiscordIdValue,
    MessageTextValue,
    StageInstanceDiscordIdValue,
    StageInstanceTopicNameValue,
    UserDiscordIdValue,
    WebhookDiscordIdValue,
)


class DomainEventModelConvertor:
    _metadata = frozenset(field.name for field in fields(DomainEvent))
    _retort = Retort(
        recipe=[
            name_mapping(extra_in=ExtraForbid()),
            name_mapping(DomainEvent, skip={"id", "created_at", "type", "version"}),
            *(dumper(tp, attrgetter("value")) for tp in _STRING_VALUES),
            *(
                loader(tp, lambda value, cls=tp: cls(_value=_string(value)))
                for tp in _STRING_VALUES
            ),
            dumper(EntityIdValue, lambda value: str(value.value)),
            loader(EntityIdValue, lambda value: EntityIdValue(UUID(value))),
            dumper(AggregateVersion, attrgetter("value")),
            loader(AggregateVersion, AggregateVersion),
            dumper(datetime, _utc),
            validator(datetime, lambda value: value.utcoffset() is not None),
            dumper(tuple, list, chain=Chain.LAST),
            dumper(frozenset[ReactionKeyValue], _ordered_reactions, chain=Chain.FIRST),
            dumper(frozenset, list, chain=Chain.LAST),
        ]
    )

    def __init__(self, event_type_map: DomainEventTypeMap) -> None:
        self._event_type_map = event_type_map

    def to_orm(
        self,
        event: DomainEvent,
        *,
        observation_id: UUID | None = None,
    ) -> DomainEventModel:
        event_class = self._event_type_map.get(event.type.value, event.version)

        if event_class is not type(event):
            raise DomainEventConversionException(event_id=event.id)

        try:
            data = cast(dict[str, object], self._retort.dump(event))

            return DomainEventModel(
                aggregate_id=event.aggregate_id.value,
                aggregate_version=event.aggregate_version.value,
                event_id=event.id,
                event_type=event.type.value,
                schema_version=event.version,
                created_at=event.created_at,
                observation_id=observation_id,
                payload={
                    key: value
                    for key, value in data.items()
                    if key not in self._metadata
                },
            )

        except Exception as err:
            raise DomainEventConversionException(event_id=event.id) from err

    def from_orm(self, model: DomainEventModel) -> DomainEvent:
        event_class = self._event_type_map.get(model.event_type, model.schema_version)

        if not isinstance(model.payload, dict) or self._metadata.intersection(
            model.payload
        ):
            raise DomainEventConversionException(event_id=model.event_id)

        try:
            event = self._retort.load(
                {
                    **model.payload,
                    "aggregate_id": str(model.aggregate_id),
                    "aggregate_version": model.aggregate_version,
                },
                event_class,
            )

        except Exception as err:
            raise DomainEventConversionException(event_id=model.event_id) from err

        event.id = model.event_id
        event.created_at = model.created_at

        return event
