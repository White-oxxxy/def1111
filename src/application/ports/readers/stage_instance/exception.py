from src.application.ports.readers.exception import AnalyticsException


class StageInstanceException(AnalyticsException):
    @property
    def message(self) -> str:
        return "Stage instance operation failed"
