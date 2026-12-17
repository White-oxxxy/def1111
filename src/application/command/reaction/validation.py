from src.application.command.observation import valid_id
from src.domain.values.reaction.base import (
    EmojiKeyValue,
    ReactionKeyValue,
    ReactionType,
)
from src.domain.values.user import UserDiscordIdValue


def valid_reaction(value: object) -> bool:
    return (
        isinstance(value, ReactionKeyValue)
        and isinstance(value.user_discord_id, UserDiscordIdValue)
        and valid_id(value.user_discord_id.value)
        and isinstance(value.emoji_key, EmojiKeyValue)
        and isinstance(value.reaction_type, ReactionType)
    )
