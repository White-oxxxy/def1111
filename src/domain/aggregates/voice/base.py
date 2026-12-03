from dataclasses import (
    dataclass,
    field,
)

from src.domain.aggregates.activity.base import ActivityAggregate
from src.domain.aggregates.voice.exception import (
    EventTypeIsntBelongToVoiceException,
    UnsupportedVoiceEventException,
    VoiceObrevationDifferentStreamException,
)
from src.domain.event.base import DomainEvent
from src.domain.event.voice import (
    ConnectedVoiceStateRecordedDomainEvent,
    VoiceChannelJoinedDomainEvent,
    VoiceChannelLeftDomainEvent,
    VoiceChannelMovedDomainEvent,
    VoiceChannelObservationInterruptedDomainEvent,
    VoiceDomainEvent,
    VoiceFlagsChangedDomainEvent,
    VoicePresenceDiscoveredDomainEvent,
    VoicePresenceReconcliedDomainEvent,
    VoiceStateRecordedDomainEvent,
)


@dataclass(
    kw_only=True,
    slots=True,
)
class VoiceAggregate(ActivityAggregate): ...