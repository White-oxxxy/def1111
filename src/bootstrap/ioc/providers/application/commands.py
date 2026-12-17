from dishka import Provider, Scope, provide

from src.application.command.media.store_message_media.handler import (
    StoreMessageMediaCommandHandler,
)
from src.application.command.message.import_message.handler import (
    ImportMessageCommandHandler,
)
from src.application.command.message.observe_message_created.handler import (
    ObserveMessageCreatedCommandHandler,
)
from src.application.command.message.observe_message_deleted.handler import (
    ObserveMessageDeletedCommandHandler,
)
from src.application.command.message.observe_message_edited.handler import (
    ObserveMessageEditedCommandHandler,
)
from src.application.command.message.observe_messages_bulk_deleted.handler import (
    ObserveMessagesBulkDeletedCommandHandler,
)
from src.application.command.reaction.clear_emoji_reactions.handler import (
    ClearEmojiReactionsCommandHandler,
)
from src.application.command.reaction.clear_message_reactions.handler import (
    ClearMessageReactionsCommandHandler,
)
from src.application.command.reaction.observe_reaction_added.handler import (
    ObserveReactionAddedCommandHandler,
)
from src.application.command.reaction.observe_reaction_removed.handler import (
    ObserveReactionRemovedCommandHandler,
)
from src.application.command.reaction.record_reaction_snapshot.handler import (
    RecordReactionSnapshotCommandHandler,
)
from src.application.command.stage.change_stage_topic.handler import (
    ChangeStageTopicCommandHandler,
)
from src.application.command.stage.discover_stage_instance.handler import (
    DiscoverStageInstanceCommandHandler,
)
from src.application.command.stage.end_stage_instance.handler import (
    EndStageInstanceCommandHandler,
)
from src.application.command.stage.observe_stage_started.handler import (
    ObserveStageStartedCommandHandler,
)
from src.application.command.voice.interrupt_voice_observation.handler import (
    InterruptVoiceObservationCommandHandler,
)
from src.application.command.voice.observe_voice_state.handler import (
    ObserveVoiceStateCommandHandler,
)
from src.application.command.voice.reconcile_voice_state.handler import (
    ReconcileVoiceStateCommandHandler,
)


class CommandsProvider(Provider):
    observe_message_created = provide(
        ObserveMessageCreatedCommandHandler,
        scope=Scope.REQUEST,
    )
    import_message = provide(
        ImportMessageCommandHandler,
        scope=Scope.REQUEST,
    )
    observe_message_edited = provide(
        ObserveMessageEditedCommandHandler,
        scope=Scope.REQUEST,
    )
    observe_message_deleted = provide(
        ObserveMessageDeletedCommandHandler,
        scope=Scope.REQUEST,
    )
    observe_messages_bulk_deleted = provide(
        ObserveMessagesBulkDeletedCommandHandler,
        scope=Scope.REQUEST,
    )
    observe_reaction_added = provide(
        ObserveReactionAddedCommandHandler,
        scope=Scope.REQUEST,
    )
    observe_reaction_removed = provide(
        ObserveReactionRemovedCommandHandler,
        scope=Scope.REQUEST,
    )
    clear_emoji_reactions = provide(
        ClearEmojiReactionsCommandHandler,
        scope=Scope.REQUEST,
    )
    clear_message_reactions = provide(
        ClearMessageReactionsCommandHandler,
        scope=Scope.REQUEST,
    )
    record_reaction_snapshot = provide(
        RecordReactionSnapshotCommandHandler,
        scope=Scope.REQUEST,
    )
    observe_voice_state = provide(
        ObserveVoiceStateCommandHandler,
        scope=Scope.REQUEST,
    )
    interrupt_voice_observation = provide(
        InterruptVoiceObservationCommandHandler,
        scope=Scope.REQUEST,
    )
    reconcile_voice_state = provide(
        ReconcileVoiceStateCommandHandler,
        scope=Scope.REQUEST,
    )
    discover_stage_instance = provide(
        DiscoverStageInstanceCommandHandler,
        scope=Scope.REQUEST,
    )
    observe_stage_started = provide(
        ObserveStageStartedCommandHandler,
        scope=Scope.REQUEST,
    )
    change_stage_topic = provide(
        ChangeStageTopicCommandHandler,
        scope=Scope.REQUEST,
    )
    end_stage_instance = provide(
        EndStageInstanceCommandHandler,
        scope=Scope.REQUEST,
    )
    store_message_media = provide(
        StoreMessageMediaCommandHandler,
        scope=Scope.REQUEST,
    )
