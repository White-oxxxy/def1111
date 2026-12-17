from src.application.ports.readers.exception import AnalyticsException


class ReactionException(AnalyticsException):
    @property
    def message(self) -> str:
        return "Reaction operation failed"
