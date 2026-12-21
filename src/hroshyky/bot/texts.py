"""Bot texts in Ukrainian and English."""

START = {
    "uk": (
        "Привіт! Я hroshyky, записник витрат.\n\n"
        "Поки що я вмію лише вітатися. Гаманці й запис витрат з'являться наступними."
    ),
    "en": (
        "Hi! I'm hroshyky, an expense tracker.\n\n"
        "For now I can only say hello. Wallets and expenses are coming next."
    ),
}


def pick(texts: dict[str, str], language_code: str | None) -> str:
    """Choose by the Telegram app language: Ukrainian for `uk`, English for anything else."""
    language = (language_code or "").split("-")[0].lower()
    return texts.get(language, texts["en"])
