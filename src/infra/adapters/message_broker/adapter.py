import logging
from dataclasses import dataclass

from faststream.confluent import KafkaBroker

from src.infra.adapters.log.constants import LogType
from src.infra.adapters.message_broker.exception import IncorrectMessageBodyException
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.port import MessageBroker

logger = logging.getLogger(__name__)


@dataclass
class FastStreamKafkaAdapter(MessageBroker):
    broker: KafkaBroker

    async def publish_message(
        self,
        key: str | None,
        queue_name: str,
        p_message: Message,
    ) -> None:
        if not isinstance(p_message.body, bytes):
            logger.warning(
                msg="Confluent broker: unsupported message's bode content!",
                extra={
                    "message_id": p_message.id,
                    "log_type": LogType.DEV,
                },
            )
            
            raise IncorrectMessageBodyException()

        await self.broker.publish(
            p_message.body,
            topic=queue_name,
            key=key.encode("utf-8") if key is not None else None,
            partition=p_message.partition,
            timestamp_ms=p_message.timestamp_ms,
            headers=p_message.headers,
            no_confirm=False,
        )
        
        logger.info(
            msg="Confluent broker: Message published!",
            extra={
                "message_id": p_message.id,
                "log_type": LogType.DEV,
            },
        )