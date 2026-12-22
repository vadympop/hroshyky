from aiogram.fsm.storage.redis import RedisStorage

from hroshyky.bot.utils.consts import DIALOG_LIFETIME


def create_storage(redis_url: str) -> RedisStorage:
    """Keeps unfinished dialogs in Redis, so that a restart or an update does not lose them."""
    return RedisStorage.from_url(
        redis_url,
        # Fail instead of hanging: Telegram then sends the update again.
        connection_kwargs={"socket_connect_timeout": 5, "socket_timeout": 5},
        state_ttl=DIALOG_LIFETIME,
        data_ttl=DIALOG_LIFETIME,
    )
