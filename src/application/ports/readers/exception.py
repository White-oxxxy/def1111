from src.application.exception import ApplicationException


class AnalyticsException(ApplicationException):
    @property
    def message(self) -> str:
        return "Analytics operation failed"

    def __str__(self) -> str:
        return self.message


class InvalidAnalyticsQueryException(AnalyticsException):
    @property
    def message(self) -> str:
        return "Invalid analytics query"


class InvalidAnalyticsDocumentException(AnalyticsException):
    @property
    def message(self) -> str:
        return "Invalid analytics document"
