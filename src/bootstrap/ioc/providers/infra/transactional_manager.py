from dishka import Provider, Scope, from_context, provide
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.transactional_manager import TransactionalManager
from src.infra.adapters.transactional_manager.adapter import (
    SQLAlchemyTransactionalManagerAdapter,
)


class TransactionalManagerProvider(Provider):
    session = from_context(AsyncSession, scope=Scope.REQUEST)
    transactional_manager = provide(
        SQLAlchemyTransactionalManagerAdapter,
        provides=TransactionalManager,
        scope=Scope.REQUEST,
    )
