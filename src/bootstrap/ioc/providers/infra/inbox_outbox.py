from dishka import Provider, Scope, provide

from src.infra.adapters.inbox_outbox.adapters.inbox import SQLAlchemyInboxAdapter
from src.infra.adapters.inbox_outbox.adapters.outbox import SQLAlchemyOutboxAdapter
from src.infra.adapters.inbox_outbox.ports.inbox import Inbox
from src.infra.adapters.inbox_outbox.ports.outbox import Outbox
from src.infra.adapters.observations.message import MessageObservedHandler
from src.infra.adapters.observations.reaction import ReactionObservedHandler
from src.infra.adapters.observations.stage import StageObservedHandler
from src.infra.adapters.observations.voice import VoiceObservedHandler


class InboxOutboxProvider(Provider):
    inbox = provide(SQLAlchemyInboxAdapter, provides=Inbox, scope=Scope.REQUEST)
    outbox = provide(SQLAlchemyOutboxAdapter, provides=Outbox, scope=Scope.REQUEST)
    message_observed = provide(MessageObservedHandler, scope=Scope.REQUEST)
    reaction_observed = provide(ReactionObservedHandler, scope=Scope.REQUEST)
    voice_observed = provide(VoiceObservedHandler, scope=Scope.REQUEST)
    stage_observed = provide(StageObservedHandler, scope=Scope.REQUEST)
