from src.application.ports.readers.exception import AnalyticsException


class StatisticsException(AnalyticsException):
    @property
    def message(self) -> str:
        return "Cannot read analytics statistics"
