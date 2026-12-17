import pytest

from src.application.projection.activity import ActivityEventConvertor
from src.application.projection.reaction.convertor import ReactionEventConvertor
from src.domain.aggregates.reaction.base import MessageReactionAggregate
from src.domain.event import reaction
from tests.factories.events import make_event


@pytest.mark.parametrize(
    ("event_type", "action"),
    [
        (reaction.ReactionAddedDomainEvent, "ADD"),
        (reaction.ReactionRemovedDomainEvent, "REMOVE"),
        (reaction.EmojiReactionsClearedDomainEvent, "CLEAR_EMOJI"),
        (reaction.ReactionsClearedDomainEvent, "CLEAR_ALL"),
        (reaction.ReactionStateSnapshotRecordedDomainEvent, "SNAPSHOT"),
        (reaction.MessageReactionClosedDomainEvent, "CLOSE"),
    ],
)
def test_reaction_action(
    event_type: type[reaction.ReactionDomainEvent],
    action: str,
) -> None:
    event = make_event(event_type)
    model = ReactionEventConvertor.from_event(event)
    assert model.action == action
    assert bool(model.actor_id) == (action in {"ADD", "REMOVE"})
    assert bool(model.emoji_value) == (action in {"ADD", "REMOVE", "CLEAR_EMOJI"})


def test_snapshot_and_participants() -> None:
    snapshot = make_event(reaction.ReactionStateSnapshotRecordedDomainEvent)
    aggregate = MessageReactionAggregate(id=snapshot.aggregate_id)
    aggregate.observe(snapshot)
    active = ReactionEventConvertor.from_aggregate(aggregate, snapshot).reactions
    assert {row.emoji_value for row in active} == {"123", "👍"}
    assert not ActivityEventConvertor.from_event(snapshot).participants

    added = make_event(reaction.ReactionAddedDomainEvent)
    people = ActivityEventConvertor.from_event(added).participants
    assert {(p.user_id, p.role) for p in people} == {
        ("1", "ACTOR"),
        ("88", "MESSAGE_AUTHOR"),
    }
