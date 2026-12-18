from dataclasses import dataclass


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class S3Settings:
    bucket: str
    endpoint_url: str | None = None
    region: str | None = None
    signature_version: str = "s3v4"
