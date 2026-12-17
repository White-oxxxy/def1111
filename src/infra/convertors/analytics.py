from datetime import UTC, datetime
from typing import cast

from adaptix import Chain, Retort, dumper, validator
from adaptix.load_error import LoadError

from src.application.ports.readers.exception import InvalidAnalyticsDocumentException


def _utc(value: datetime) -> str:
    if value.utcoffset() is None:
        raise InvalidAnalyticsDocumentException()

    return value.astimezone(UTC).isoformat()


class AnalyticsDocumentConvertor:
    _retort = Retort(
        recipe=[
            dumper(tuple, list, chain=Chain.LAST),
            dumper(datetime, _utc),
            validator(datetime, lambda value: value.utcoffset() is not None),
        ],
    )

    def to_document(self, item: object) -> dict[str, object]:
        return cast(dict[str, object], self._retort.dump(item))

    def from_document[T](self, source: dict[str, object], model: type[T]) -> T:
        try:
            return self._retort.load(source, model)

        except LoadError as err:
            raise InvalidAnalyticsDocumentException() from err
