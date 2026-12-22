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
