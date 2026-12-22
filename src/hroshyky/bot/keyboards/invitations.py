from collections.abc import Sequence
from enum import StrEnum

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from hroshyky.bot.utils.formatting import format_date
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.invitations.models import Invitation


class InvitationsScreen(StrEnum):
    LIST = "list"
    CREATE = "create"


class OpenInvitations(CallbackData, prefix="invitations"):
    screen: InvitationsScreen


class InvitationAction(StrEnum):
    VIEW = "view"
    CANCEL = "cancel"


class InvitationButton(CallbackData, prefix="invitation"):
    action: InvitationAction
    invitation_id: int


def invitations(open_: Sequence[Invitation], t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for invitation in open_:
        builder.button(
            text=t.open_invitation.format(
                number=invitation.id, date=format_date(invitation.expires_at)
            ),
            callback_data=InvitationButton(
                action=InvitationAction.VIEW, invitation_id=invitation.id
            ),
        )
    builder.button(
        text=t.create_invitation, callback_data=OpenInvitations(screen=InvitationsScreen.CREATE)
    )
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(1).export())


def invitation(invitation: Invitation, t: Texts) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text=t.cancel_invitation,
        callback_data=InvitationButton(action=InvitationAction.CANCEL, invitation_id=invitation.id),
    )
    builder.button(text=t.back, callback_data=OpenInvitations(screen=InvitationsScreen.LIST))
    return InlineKeyboardMarkup(inline_keyboard=builder.adjust(1).export())
