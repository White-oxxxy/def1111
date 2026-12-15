from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaFile:
    data: bytes = field(repr=False)
    content_type: str


@dataclass
class MediaStorage(ABC):
    @abstractmethod
    async def upload(
        self,
        key: str,
        media: MediaFile,
    ) -> None: ...

    @abstractmethod
    async def download(self, key: str) -> MediaFile: ...

    @abstractmethod
    async def delete(self, key: str) -> None: ...

    @abstractmethod
    async def get_download_url(
        self,
        key: str,
        *,
        expires_in: int,
    ) -> str: ...
