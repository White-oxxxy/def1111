from src.domain.event import message, reaction, stage, voice
from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.event import EventDeletedEvent
from src.domain.event_store.base import DomainEventTypeMap

ACTIVITY_EVENTS: tuple[type[ActivityDomainEvent], ...] = (
    message.MessageCreatedDomainEvent,
    message.MessageDiscoveredInHistoryDomainEvent,
    message.MessageEditedDomainEvent,
    message.MessageDeletedDomainEvent,
    reaction.ReactionAddedDomainEvent,
    reaction.ReactionRemovedDomainEvent,
    reaction.ReactionsClearedDomainEvent,
    reaction.EmojiReactionsClearedDomainEvent,
    reaction.ReactionStateSnapshotRecordedDomainEvent,
    reaction.MessageReactionClosedDomainEvent,
    voice.VoicePresenceDiscoveredDomainEvent,
    voice.VoicePresenceReconciledDomainEvent,
    voice.VoiceChannelJoinedDomainEvent,
    voice.VoiceChannelMovedDomainEvent,
    voice.VoiceFlagsChangedDomainEvent,
    voice.VoiceChannelLeftDomainEvent,
    voice.VoiceChannelObservationInterruptedDomainEvent,
    stage.StageInstanceDiscoveredDomainEvent,
    stage.StageInstanceStartedDomainEvent,
    stage.StageTopicChangedDomainEvent,
    stage.StageInstanceEndedDomainEvent,
)


def create_domain_event_type_map() -> DomainEventTypeMap:
    contracts = DomainEventTypeMap()

    for event_class in ACTIVITY_EVENTS:
        contracts.register(
            event_name=event_class.event_name,
            version=1,
            event_class=event_class,
        )

    contracts.register(
        event_name="core.event_deleted",
        version=1,
        event_class=EventDeletedEvent,
    )

    return contracts
