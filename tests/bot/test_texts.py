from collections.abc import Mapping
from dataclasses import fields
from string import Formatter

import pytest

from hroshyky.bot.utils.texts import EN, TEXTS, UK, Texts
from hroshyky.core.exceptions import DomainError
from hroshyky.domains import services  # noqa: F401 - loads every domain and its errors
from hroshyky.domains.bills.enums import Unit
from hroshyky.domains.categories.enums import DefaultCategory
from hroshyky.domains.imports.workbook import ReviewReason
from hroshyky.domains.transactions.enums import TransactionType
from hroshyky.domains.users.enums import Language
from hroshyky.domains.wallets.enums import WalletType


def placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in Formatter().parse(text) if name}


def test_every_language_has_texts() -> None:
    assert set(TEXTS) == set(Language)


@pytest.mark.parametrize("field", [field.name for field in fields(Texts)])
def test_languages_match(field: str) -> None:
    uk, en = getattr(UK, field), getattr(EN, field)

    if isinstance(uk, Mapping):
        assert uk.keys() == en.keys()
        assert all(uk.values())
        assert all(en.values())
    else:
        assert uk
        assert en
        assert placeholders(uk) == placeholders(en)


def test_everything_has_a_name() -> None:
    assert set(EN.category_names) == set(DefaultCategory)
    assert set(EN.units) == set(Unit)
    assert set(EN.wallet_types) == set(WalletType)
    assert set(EN.transaction_types) == set(TransactionType)
    assert set(EN.review_titles) == set(ReviewReason)
    assert set(EN.errors) == set(DomainError.__subclasses__())
