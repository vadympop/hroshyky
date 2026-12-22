"""How the bot writes the summary of a month."""

import datetime
from decimal import Decimal

from hroshyky.bot.utils.consts import NBSP
from hroshyky.bot.utils.formatting import category_name, format_money
from hroshyky.bot.utils.texts import Texts
from hroshyky.domains.summaries.service import Period, Summary
from hroshyky.domains.wallets.enums import Currency


def month_title(day: datetime.date, t: Texts) -> str:
    name = t.months[day.month]
    return f"{name[0].upper()}{name[1:]} {day.year}"


def summary_report(summary: Summary, t: Texts) -> str:
    period = summary.period
    lines = [f"📊 {month_title(period.last, t)}{_days(period)}", ""]
    if not (summary.spent or summary.received or summary.without_rate):
        lines.append(t.no_summary)
    else:
        lines.append(t.spent.format(amount=_euros(summary.spent)))
        if summary.previous_spent > 0:
            lines.append(_comparison(summary, t))
        if summary.received:
            lines.append(t.received.format(amount=_euros(summary.received)))
    if summary.categories:
        lines.append("")
    for category, total in summary.categories:
        name = category_name(category, t) if category else t.no_category
        line = f"{name}: {_euros(total)}"
        # With money that came back, the parts of a whole make no sense.
        if total > 0 and summary.spent > 0:
            line += f" ({_percent(total / summary.spent)})"
        lines.append(line)
    notes = [
        t.summary_without_rate.format(amount=format_money(amount, currency))
        for currency, amount in summary.without_rate.items()
    ]
    if summary.has_other_currencies:
        notes.append(t.summary_rates)
    if notes:
        lines += ["", *notes]
    return "\n".join(lines)


def _comparison(summary: Summary, t: Texts) -> str:
    previous = summary.previous
    name = t.months[previous.last.month]
    if previous.last.year != summary.period.last.year:
        name = f"{name} {previous.last.year}"
    change = summary.spent / summary.previous_spent - 1
    percent = _percent(abs(change))
    text = t.spent_more if change > 0 else t.spent_less
    if percent == _percent(Decimal(0)):
        text = t.spent_the_same
    return text.format(
        percent=percent, month=f"{name}{_days(previous)}", amount=_euros(summary.previous_spent)
    )


def _days(period: Period) -> str:
    """Which days of the month these are, if not all."""
    if period.is_whole_month:
        return ""
    return f", {period.first.day}–{period.last.day}" if period.last.day > 1 else ", 1"


def _euros(amount: Decimal) -> str:
    return format_money(amount, Currency.EUR)


def _percent(part: Decimal) -> str:
    return f"{part * 100:.0f}{NBSP}%"
