from src.infra.adapters.message_broker.integration_events.observation import (
    MessageObservation,
    MessageObservedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.reaction_observation import (
    ReactionObservation,
)
from src.infra.adapters.message_broker.integration_events.stage_observation import (
    StageObservation,
)
from src.infra.adapters.message_broker.integration_events.voice_observation import (
    VoiceObservation,
)
from src.infra.adapters.message_broker.routing import KafkaEventRouter


def test_message_routes(
    observation: MessageObservedIntegrationEvent,
    message_change: MessageObservation,
) -> None:
    router = KafkaEventRouter()
    assert router.route(observation) == ("discord.collector.messages.v1", "11:22")
    assert router.route(message_change) == router.route(observation)


def test_reaction_route(reaction_observation: ReactionObservation) -> None:
    assert KafkaEventRouter().route(reaction_observation) == (
        "discord.collector.messages.v1",
        "11:22",
    )


def test_voice_route(voice_observation: VoiceObservation) -> None:
    assert KafkaEventRouter().route(voice_observation) == (
        "discord.collector.voice.v1",
        "11:22",
    )


def test_stage_route(stage_observation: StageObservation) -> None:
    assert KafkaEventRouter().route(stage_observation) == (
        "discord.collector.stage.v1",
        "11:44",
    )
