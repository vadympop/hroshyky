"""Inviting people. The service refuses everyone but owners, so the handlers do not check."""

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.deep_linking import create_start_link

from hroshyky.bot.handlers.common import show
from hroshyky.bot.keyboards import invitations as keyboards
from hroshyky.bot.keyboards.invitations import (
    InvitationAction,
    InvitationButton,
    InvitationsScreen,
    OpenInvitations,
)
from hroshyky.bot.utils.filters import MenuButton
from hroshyky.bot.utils.formatting import format_date
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.invitations.models import Invitation
from hroshyky.domains.services import Services
from hroshyky.domains.users.models import User


def create_router() -> Router:
    router = Router(name="invitations")
    message, callback = router.message, router.callback_query

    message.register(show_invitations, Command("invitations"))
    message.register(show_invitations, MenuButton("menu_invitations"))
    callback.register(show_invitations, OpenInvitations.filter(F.screen == InvitationsScreen.LIST))
    callback.register(create, OpenInvitations.filter(F.screen == InvitationsScreen.CREATE))
    callback.register(show_invitation, InvitationButton.filter(F.action == InvitationAction.VIEW))
    callback.register(cancel, InvitationButton.filter(F.action == InvitationAction.CANCEL))
    return router


async def show_invitations(
    event: Message | CallbackQuery, state: FSMContext, services: Services, user: User, t: Texts
) -> None:
    await state.clear()
    open_ = await services.invitations.list_open(user)
    joined = await services.invitations.list_joined(user)
    lines = [t.invitations]
    if joined:
        lines += ["", t.joined]
        lines += [
            f"• {invitation.used_by_name}, {format_date(invitation.used_at)}"
            for invitation in joined
            if invitation.used_at
        ]
    await show(event, "\n".join(lines), keyboards.invitations(open_, t))


async def create(
    callback: CallbackQuery, bot: Bot, services: Services, user: User, t: Texts
) -> None:
    await _show_link(callback, bot, await services.invitations.create(user), t)


async def show_invitation(
    callback: CallbackQuery,
    callback_data: InvitationButton,
    bot: Bot,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    invitation = await services.invitations.get_open(user, callback_data.invitation_id)
    await _show_link(callback, bot, invitation, t)


async def cancel(
    callback: CallbackQuery,
    callback_data: InvitationButton,
    state: FSMContext,
    services: Services,
    user: User,
    t: Texts,
) -> None:
    await services.invitations.cancel(user, callback_data.invitation_id)
    await show_invitations(callback, state, services, user, t)


async def _show_link(callback: CallbackQuery, bot: Bot, invitation: Invitation, t: Texts) -> None:
    text = t.invitation_details.format(
        number=invitation.id,
        date=format_date(invitation.expires_at),
        link=await create_start_link(bot, invitation.code),
    )
    await show(callback, text, keyboards.invitation(invitation, t))
