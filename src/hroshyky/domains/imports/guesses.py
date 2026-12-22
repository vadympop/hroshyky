"""Which of our categories the words in the file stand for."""

import re

from hroshyky.domains.categories.enums import DefaultCategory as C

# The category column of the purchases.
FILE_CATEGORIES = {
    "продукти": C.GROCERIES,
    "крупи": C.GROCERIES,
    "заморожене": C.GROCERIES,
    "овочі": C.VEGETABLES,
    "фрукти": C.FRUIT,
    "м'ясо": C.MEAT_AND_FISH,
    "йогурти": C.DAIRY,
    "кайзерки": C.BREAD,
    "булочки": C.BREAD,
    "випічка": C.BREAD,
    "солодке": C.SWEETS,
    "дрогерія": C.DRUGSTORE,
    "прибирання": C.HOUSEHOLD,
    "додому": C.HOUSEHOLD,
    "інше": C.OTHER,
}

SHOPS = {
    "кауф": "Kaufland",
    "лідл": "Lidl",
    "біла": "Billa",
    "теско": "Tesco",
    "терно": "Terno",
    "дм": "dm",
    "пепко": "Pepco",
    "ікеа": "IKEA",
}

# Other expenses have no category in the file, only a name. The first match wins.
_NAMES = [
    (category, re.compile(rf"\b(?:{words})", re.IGNORECASE))
    for category, words in (
        (C.TRANSPORT, r"потяг|поїзд|автобус|квит|такс[аі]|блаблакар|уклон|проїзн|мієстенк|самокат"),
        (C.SUBSCRIPTIONS, r"лайф|lifecell|ютуб|епл\b|підписк|4ка\b|юнет"),
        (C.EATING_OUT, r"мак\b|піца|чіліпіца|бістро|їда|хачапурі|кафе|ресторан"),
        (C.SWEETS, r"батончик|солодке|печиво|вафл|нутел|торт"),
        (C.CLOTHES, r"футболк|штани|кросовк|носочк"),
        (C.LEISURE, r"скіпас|каток|атракціон|зал\b"),
        (C.HEALTH, r"аналіз|таблетк|аптек"),
        (C.HOUSEHOLD, r"стірк"),
    )
]


def category_of(name: str) -> C | None:
    return next((category for category, words in _NAMES if words.search(name)), None)
