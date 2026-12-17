from src.application.ports.readers.exception import AnalyticsException


class ActivityTimelineException(AnalyticsException):
    @property
    def message(self) -> str:
        return "Activity timeline operation failed"
