from enum import StrEnum


class Language(StrEnum):
    UK = "uk"
    EN = "en"

    @classmethod
    def from_code(cls, code: str | None) -> Language:
        """Choose by an IETF tag such as `en-GB`: Ukrainian for `uk`, English for the rest."""
        return cls.UK if (code or "").split("-")[0].lower() == "uk" else cls.EN


class IdentityProvider(StrEnum):
    TELEGRAM = "telegram"
