from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from hroshyky.bot.keyboards import transactions as keyboards
from hroshyky.bot.utils.formatting import bill_items, transaction_details
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.services import Services
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.transactions.models import Transaction


async def show(
    event: Message | CallbackQuery, text: str, markup: InlineKeyboardMarkup | None = None
) -> None:
    """Send a new message, or replace the one whose button was tapped."""
    if isinstance(event, Message):
        await event.answer(text, reply_markup=markup)
        return
    if isinstance(event.message, Message):
        await event.message.edit_text(text, reply_markup=markup)
    await event.answer()


async def saved_transaction(
    title: str, transaction: Transaction, services: Services, t: Texts
) -> tuple[str, InlineKeyboardMarkup]:
    """What to say about a new transaction. An expense without a category asks for one."""
    parts = [title, transaction_details(transaction, t)]
    if transaction.bill and transaction.bill.items:
        parts.append(bill_items(transaction.bill, t))
    markup = keyboards.transaction(transaction, t)
    if transaction.type is TransactionType.EXPENSE and transaction.category is None:
        parts.append(t.ask_category)
        tree = await services.categories.get_tree(transaction.user_id)
        markup = keyboards.categories(transaction, tree, t)
    return "\n\n".join(parts), markup
