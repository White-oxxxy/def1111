from abc import ABC, abstractmethod

from src.application.ports.readers.voice_activity.read_model import (
    VoiceSession,
    VoiceStateSegment,
)


class VoiceActivityProjectionWriter(ABC):
    @abstractmethod
    async def save_session(self, item: VoiceSession, *, version: int) -> None: ...

    @abstractmethod
    async def save_segment(self, item: VoiceStateSegment, *, version: int) -> None: ...
