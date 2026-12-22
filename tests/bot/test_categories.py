from hroshyky.bot.utils.texts import EN
from tests.bot.chat import Chat


async def test_default_categories_are_listed_as_a_tree(chat: Chat) -> None:
    [text] = await chat.send(EN.menu_categories)

    lines = text.splitlines()
    assert lines[:4] == [EN.categories, "", "🛒 Groceries", "      Vegetables"]
    assert all(name in text for name in EN.category_names.values())
