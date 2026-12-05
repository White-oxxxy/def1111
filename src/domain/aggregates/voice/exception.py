from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.aggregates.exception import AggregateException
from src.domain.event.voice import VoiceDomainEvent


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class VoiceAggregateException(
    AggregateException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Voice aggregate exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class UnsupportedVoiceEventException(VoiceAggregateException):
    event: VoiceDomainEvent
    
    @property
    def message(self) -> str:
        message = f"Unsupported voice event: {type(self.event).__name__}"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class VoiceObrevationDifferentStreamException(VoiceAggregateException):
    @property
    def message(self) -> str:
        message = "Voice observation belongs to a different stream"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class EventTypeIsntBelongToVoiceException(VoiceAggregateException):
    @property
    def message(self) -> str:
        message = "Expected a voice's event"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class VoicesChannelDiscordIdCannotBeNoneException(VoiceAggregateException):
    @property
    def message(self) -> str:
        message = "Channel discord id cannot be NONE!"

        return message


@dataclass(
    frozen=True, 
    slots=True, 
    eq=False,
)
class ConnectedVoiceFlagsRequiredException(VoiceAggregateException):
    @property
    def message(self) -> str:
        message = "Voice flags are required for an observation with a channel"
        
        return message 