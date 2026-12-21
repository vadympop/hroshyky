"""Prints a link that makes whoever opens it an owner of the bot.

Run it on the server with `python -m hroshyky.bot.owner_link`. The link works once.
"""

import asyncio

from aiogram import Bot
from aiogram.utils.deep_linking import create_start_link

from hroshyky.core.config import BotSettings
from hroshyky.core.database.engine import create_engine, create_session_factory
from hroshyky.domains.services import Services


async def create_owner_link(bot: Bot, services: Services) -> str:
    # The link needs the bot's name. Ask for it first: without it an invitation is of no use.
    await bot.me()
    invitation = await services.invitations.create_for_owner()
    return await create_start_link(bot, invitation.code)


async def main() -> None:
    settings = BotSettings()
    engine = create_engine(settings)
    bot = Bot(settings.bot_token.get_secret_value())
    try:
        async with create_session_factory(engine)() as session:
            link = await create_owner_link(bot, Services.from_session(session))
    finally:
        await bot.session.close()
        await engine.dispose()
    print(link)


if __name__ == "__main__":
    asyncio.run(main())
