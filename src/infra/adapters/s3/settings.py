from dataclasses import dataclass

from src.infra.adapters.s3.exception import S3ConfigurationException


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class S3Settings:
    bucket: str
    endpoint_url: str | None = None
    region: str | None = None

    def __post_init__(self) -> None:
        if not self.bucket.strip():
            raise S3ConfigurationException()
