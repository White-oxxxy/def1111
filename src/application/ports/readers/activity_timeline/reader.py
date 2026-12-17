from abc import abstractmethod

from src.application.ports.readers.activity_timeline.query import ActivityTimelineQuery
from src.application.ports.readers.activity_timeline.read_model import ActivityEvent
from src.application.ports.readers.base import Reader
from src.application.ports.readers.read_model import Page


class ActivityTimelineReader(Reader):
    @abstractmethod
    async def read(self, query: ActivityTimelineQuery) -> Page[ActivityEvent]: ...
