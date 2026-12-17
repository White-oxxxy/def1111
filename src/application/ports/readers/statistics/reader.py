from abc import abstractmethod

from src.application.ports.readers.base import Reader
from src.application.ports.readers.statistics.query import (
    EmojiTopQuery,
    MemberStatisticsQuery,
    ParticipantRankingQuery,
    StatisticsQuery,
)
from src.application.ports.readers.statistics.read_model import (
    ActivityStatistics,
    EmojiStatistics,
    MemberStatistics,
    ParticipantStatistics,
)


class ParticipantRankingReader(Reader):
    @abstractmethod
    async def read(
        self, query: ParticipantRankingQuery
    ) -> tuple[ParticipantStatistics, ...]: ...

    @abstractmethod
    async def most_active(
        self, query: ParticipantRankingQuery
    ) -> ParticipantStatistics | None: ...


class EmojiTopReader(Reader):
    @abstractmethod
    async def read(self, query: EmojiTopQuery) -> tuple[EmojiStatistics, ...]: ...


class StatisticsReader(Reader):
    @abstractmethod
    async def read(self, query: StatisticsQuery) -> ActivityStatistics: ...

    @abstractmethod
    async def read_member(self, query: MemberStatisticsQuery) -> MemberStatistics: ...
