from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from hashlib import sha256


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaFileMetadata:
    content_type: str
    size_bytes: int
    checksum: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaFile:
    data: bytes = field(repr=False)
    content_type: str

    @property
    def metadata(self) -> MediaFileMetadata:
        return MediaFileMetadata(
            content_type=self.content_type,
            size_bytes=len(self.data),
            checksum=sha256(self.data).hexdigest(),
        )


@dataclass
class MediaStorage(ABC):
    @abstractmethod
    async def inspect(self, key: str) -> MediaFileMetadata | None: ...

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
