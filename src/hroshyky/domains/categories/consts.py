from typing import Final

from hroshyky.domains.categories.enums import DefaultCategory

# Two levels: a parent and its children, in the order they are shown.
DEFAULT_TREE: Final[dict[DefaultCategory, tuple[DefaultCategory, ...]]] = {
    DefaultCategory.GROCERIES: (
        DefaultCategory.VEGETABLES,
        DefaultCategory.FRUIT,
        DefaultCategory.MEAT_AND_FISH,
        DefaultCategory.DAIRY,
        DefaultCategory.BREAD,
        DefaultCategory.SWEETS,
        DefaultCategory.DRINKS,
    ),
    DefaultCategory.DRUGSTORE: (),
    DefaultCategory.HOUSEHOLD: (),
    DefaultCategory.EATING_OUT: (),
    DefaultCategory.CLOTHES: (),
    DefaultCategory.HOUSING: (),
    DefaultCategory.SUBSCRIPTIONS: (),
    DefaultCategory.TRANSPORT: (),
    DefaultCategory.HEALTH: (),
    DefaultCategory.LEISURE: (),
    DefaultCategory.OTHER: (),
}
