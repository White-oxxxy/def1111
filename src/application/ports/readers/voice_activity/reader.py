from abc import abstractmethod

from src.application.ports.readers.base import Reader
from src.application.ports.readers.read_model import Page
from src.application.ports.readers.voice_activity.query import VoiceActivityQuery
from src.application.ports.readers.voice_activity.read_model import (
    VoiceSession,
    VoiceStateSegment,
)


class VoiceActivityReader(Reader):
    @abstractmethod
    async def read_sessions(self, query: VoiceActivityQuery) -> Page[VoiceSession]: ...

    @abstractmethod
    async def read_segments(
        self, query: VoiceActivityQuery
    ) -> Page[VoiceStateSegment]: ...
