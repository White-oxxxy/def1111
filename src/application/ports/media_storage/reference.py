import json
from dataclasses import dataclass
from uuid import NAMESPACE_URL, UUID, uuid5


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaReference:
    guild_id: str
    message_id: str
    source: str
    media_id: str

    @property
    def file_id(self) -> UUID:
        identity = json.dumps(
            (self.guild_id, self.message_id, self.source, self.media_id),
            separators=(",", ":"),
        )

        return uuid5(NAMESPACE_URL, f"analytics:media:{identity}")

    @property
    def object_key(self) -> str:
        return f"media/{self.file_id}"
