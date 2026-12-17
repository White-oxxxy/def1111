from abc import ABC, abstractmethod

from src.application.ports.readers.stage_instance.read_model import StageInstance


class StageInstanceProjectionWriter(ABC):
    @abstractmethod
    async def save(self, item: StageInstance, *, version: int) -> None: ...
