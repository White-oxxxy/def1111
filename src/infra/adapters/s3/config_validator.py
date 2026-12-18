from src.infra.adapters.s3.exception import S3ConfigurationException
from src.infra.adapters.s3.settings import S3Settings


class S3ConfigValidator:
    @staticmethod
    def validate(settings: S3Settings) -> None:
        if not settings.bucket.strip():
            raise S3ConfigurationException()
        if not settings.signature_version.strip():
            raise S3ConfigurationException()
