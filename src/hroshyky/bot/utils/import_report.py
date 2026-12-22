"""What the bot says about a spreadsheet before it imports it."""

from collections.abc import Iterable
from decimal import Decimal

from hroshyky.bot.utils.consts import MESSAGE_LENGTH, REVIEW_LINE_LENGTH
from hroshyky.bot.utils.formatting import format_money
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.imports.workbook import Review, ReviewReason, Workbook
from hroshyky.domains.wallets.enums import Currency


def summary(new: Workbook, left_out: int, t: Texts) -> str:
    """What will be imported, by month. `left_out` rows were imported before."""
    purchases = [purchase for month in new.months for purchase in month.purchases]
    lines = [
        t.import_found.format(
            purchases=len(purchases),
            items=sum(len(purchase.items) for purchase in purchases),
            expenses=sum(len(month.expenses) for month in new.months),
        ),
        "",
        *(f"{month.first_day:%m.%Y}: {_euros(month.total)}" for month in new.months),
        t.import_total.format(total=_euros(sum((m.total for m in new.months), Decimal(0)))),
    ]
    if left_out:
        lines += ["", t.import_left_out.format(count=left_out)]
    if new.income_rows:
        lines += ["", t.import_income.format(count=new.income_rows)]
    return "\n".join(lines)


def review(reviews: Iterable[Review], t: Texts) -> list[str]:
    """What to look at, in as many messages as it takes."""
    by_reason: dict[ReviewReason, list[str]] = {}
    for found in reviews:
        line = f"• {found.sheet}, {', '.join(found.cells)}: {found.text}"
        by_reason.setdefault(found.reason, []).append(line[:REVIEW_LINE_LENGTH])
    messages = [""]
    for reason in ReviewReason:
        if reason not in by_reason:
            continue
        for line in (t.review_titles[reason], *by_reason[reason], ""):
            if len(messages[-1]) + len(line) >= MESSAGE_LENGTH:
                messages.append("")
            messages[-1] += f"{line}\n"
    return [message.strip() for message in messages if message.strip()]


def question(name: str, new: Workbook, t: Texts) -> str:
    """Which wallet is behind a name in the file, or behind the rows without one."""
    records = [r for month in new.months for r in month.records if (r.wallet or "") == name]
    text = t.ask_import_wallet if name else t.ask_import_default_wallet
    total = sum((record.amount for record in records), Decimal(0))
    return text.format(name=name, count=len(records), total=_euros(total))


def _euros(amount: Decimal) -> str:
    return format_money(amount, Currency.EUR)
