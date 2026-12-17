from src.application.ports.readers.exception import AnalyticsException


class MediaGalleryException(AnalyticsException):
    @property
    def message(self) -> str:
        return "Media gallery operation failed"
