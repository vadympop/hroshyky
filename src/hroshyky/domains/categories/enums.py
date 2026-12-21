from enum import StrEnum


class DefaultCategory(StrEnum):
    """Categories every new account starts with. Their names are translated by the interface."""

    GROCERIES = "groceries"
    VEGETABLES = "vegetables"
    FRUIT = "fruit"
    MEAT_AND_FISH = "meat_and_fish"
    DAIRY = "dairy"
    BREAD = "bread"
    SWEETS = "sweets"
    DRINKS = "drinks"
    DRUGSTORE = "drugstore"
    HOUSEHOLD = "household"
    EATING_OUT = "eating_out"
    CLOTHES = "clothes"
    HOUSING = "housing"
    SUBSCRIPTIONS = "subscriptions"
    TRANSPORT = "transport"
    HEALTH = "health"
    LEISURE = "leisure"
    OTHER = "other"


# Two levels: a parent and its children, in the order they are shown.
DEFAULT_TREE: dict[DefaultCategory, tuple[DefaultCategory, ...]] = {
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
