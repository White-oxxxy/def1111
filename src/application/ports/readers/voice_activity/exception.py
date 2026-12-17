from src.application.ports.readers.exception import AnalyticsException


class VoiceActivityException(AnalyticsException):
    @property
    def message(self) -> str:
        return "Voice activity operation failed"
