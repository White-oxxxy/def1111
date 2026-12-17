from abc import abstractmethod

from src.application.ports.readers.base import Reader
from src.application.ports.readers.read_model import Page
from src.application.ports.readers.stage_instance.query import StageInstanceQuery
from src.application.ports.readers.stage_instance.read_model import StageInstance


class StageInstanceReader(Reader):
    @abstractmethod
    async def read(self, query: StageInstanceQuery) -> Page[StageInstance]: ...
