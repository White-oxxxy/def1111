from dishka import Provider, Scope, provide

from src.application.ports.event_bus import EventBus
from src.infra.adapters.event_bus import EventBusAdapter
from src.infra.adapters.inbox_outbox.adapters.outbox import SQLAlchemyOutboxAdapter
from src.infra.adapters.inbox_outbox.ports.outbox import Outbox


class EventBusProvider(Provider):
    outbox = provide(
        SQLAlchemyOutboxAdapter,
        provides=Outbox,
        scope=Scope.REQUEST,
    )
    event_bus = provide(
        EventBusAdapter,
        provides=EventBus,
        scope=Scope.REQUEST,
    )
