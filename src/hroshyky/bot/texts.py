"""Every text the bot shows. A text missing in one language is a type error."""

from collections.abc import Mapping
from dataclasses import dataclass

from hroshyky.core.exceptions import DomainError
from hroshyky.domains.categories.enums import DefaultCategory as C
from hroshyky.domains.categories.exceptions import CategoryNotFoundError
from hroshyky.domains.invitations.exceptions import (
    InvalidInvitationError,
    InvitationNotFoundError,
    OwnerOnlyError,
)
from hroshyky.domains.invitations.service import LIFETIME
from hroshyky.domains.transactions.exceptions import (
    DifferentCurrencyError,
    InvalidAmountError,
    InvalidDateError,
    InvalidNoteError,
    SameWalletError,
    SplitAmountError,
    TransactionNotFoundError,
)
from hroshyky.domains.transactions.models import NOTE_MAX_LENGTH
from hroshyky.domains.users.enums import Language
from hroshyky.domains.wallets.enums import WalletType
from hroshyky.domains.wallets.exceptions import (
    InvalidWalletNameError,
    WalletArchivedError,
    WalletNameTakenError,
    WalletNotFoundError,
)
from hroshyky.domains.wallets.models import NAME_MAX_LENGTH


@dataclass(frozen=True, slots=True, kw_only=True)
class Texts:
    # Buttons
    menu_wallets: str
    menu_categories: str
    menu_language: str
    menu_invitations: str
    add_wallet: str
    archived_wallets: str
    archive: str
    restore: str
    back: str
    cancel: str
    zero_balance: str
    create_invitation: str
    cancel_invitation: str
    open_invitation: str

    # Start and settings
    welcome: str
    welcome_back: str
    became_owner: str
    invite_only: str
    press_start: str
    choose_language: str
    language_changed: str

    # Wallets
    wallets: str
    no_wallets: str
    archived_title: str
    no_archived: str
    wallet_details: str
    archived_mark: str
    ask_name: str
    ask_type: str
    ask_currency: str
    ask_opening_balance: str
    bad_amount: str
    wallet_created: str

    # Categories
    categories: str

    # Invitations
    invitations: str
    joined: str
    invitation_details: str

    # Everything else
    cancelled: str
    not_understood: str
    outdated_button: str
    unexpected_error: str

    wallet_types: Mapping[WalletType, str]
    category_names: Mapping[C, str]
    errors: Mapping[type[DomainError], str]
    commands: Mapping[str, str]


UK = Texts(
    menu_wallets="👛 Гаманці",
    menu_categories="🗂 Категорії",
    menu_language="🌐 Мова",
    menu_invitations="✉️ Запрошення",
    add_wallet="➕ Додати гаманець",
    archived_wallets="🗄 Архів ({count})",
    archive="🗄 В архів",
    restore="↩️ Повернути",
    back="« Назад",
    cancel="Скасувати",
    zero_balance="Почати з нуля",
    create_invitation="➕ Створити запрошення",
    cancel_invitation="🚫 Скасувати запрошення",
    open_invitation="🔗 №{number}, діє до {date}",
    welcome=(
        "Привіт! Я hroshyky, записник витрат.\n\n"
        "Почніть із гаманця: додайте картку або готівку й вкажіть, скільки там зараз."
    ),
    welcome_back="З поверненням! Оберіть, що зробити.",
    became_owner="Тепер ви власник бота й можете запрошувати людей.",
    invite_only="Поки що бот працює лише за запрошенням. Відкрийте його за посиланням-запрошенням.",
    press_start="Щоб почати, надішліть /start.",
    choose_language="Оберіть мову:",
    language_changed="Готово, тепер я пишу українською.",
    wallets="Ваші гаманці:",
    no_wallets="Гаманців ще немає. Додайте перший.",
    archived_title="Гаманці в архіві:",
    no_archived="В архіві порожньо.",
    wallet_details="{wallet}\n\nБаланс: {balance}",
    archived_mark="В архіві",
    ask_name="Як назвати гаманець? Наприклад: Tatra, Mono, Готівка.",
    ask_type="Що це за гаманець?",
    ask_currency="У якій він валюті?",
    ask_opening_balance="Скільки там зараз? Наприклад: 1250,50. Борг пишіть зі знаком мінус.",
    bad_amount="Не можу прочитати суму. Напишіть число, наприклад 1250,50.",
    wallet_created="Гаманець додано.",
    categories="Ваші категорії:",
    invitations=f"Кожне запрошення впускає одну людину й діє {LIFETIME.days} днів.",
    joined="Приєдналися:",
    invitation_details=(
        "Запрошення №{number}, діє до {date}. Надішліть це посилання одній людині:\n\n{link}"
    ),
    cancelled="Скасовано.",
    not_understood="Не розумію. Скористайтеся кнопками внизу.",
    outdated_button="Ця кнопка вже не діє. Відкрийте меню ще раз.",
    unexpected_error="Щось пішло не так. Спробуйте ще раз.",
    wallet_types={
        WalletType.CARD: "💳 Картка",
        WalletType.CASH: "💵 Готівка",
        WalletType.OTHER: "👛 Інше",
    },
    category_names={
        C.GROCERIES: "🛒 Продукти",
        C.VEGETABLES: "Овочі",
        C.FRUIT: "Фрукти",
        C.MEAT_AND_FISH: "М'ясо й риба",
        C.DAIRY: "Молочне",
        C.BREAD: "Хліб і випічка",
        C.SWEETS: "Солодке",
        C.DRINKS: "Напої",
        C.DRUGSTORE: "🧴 Дрогерія",
        C.HOUSEHOLD: "🏠 Для дому",
        C.EATING_OUT: "🍽 Кафе й ресторани",
        C.CLOTHES: "👕 Одяг",
        C.HOUSING: "🔑 Житло й комунальні",
        C.SUBSCRIPTIONS: "📱 Зв'язок і підписки",
        C.TRANSPORT: "🚌 Транспорт",
        C.HEALTH: "💊 Здоров'я",
        C.LEISURE: "🎬 Дозвілля",
        C.OTHER: "📦 Інше",
    },
    errors={
        WalletNotFoundError: "Такого гаманця немає.",
        WalletNameTakenError: "Гаманець із такою назвою вже є. Оберіть іншу назву.",
        InvalidWalletNameError: f"Назва має містити від 1 до {NAME_MAX_LENGTH} символів.",
        InvalidInvitationError: (
            "Це запрошення не діє: його вже використали, скасували або минув його строк. "
            "Попросіть нове."
        ),
        InvitationNotFoundError: "Це запрошення вже використали, скасували або минув його строк.",
        OwnerOnlyError: "Запрошувати людей може лише власник бота.",
        WalletArchivedError: "Цей гаманець в архіві. Спершу поверніть його.",
        TransactionNotFoundError: "Такого запису вже немає.",
        InvalidAmountError: "Сума має бути більшою за нуль.",
        SameWalletError: "Оберіть інший гаманець: цей уже використано.",
        DifferentCurrencyError: "Розділити витрату можна лише між гаманцями в одній валюті.",
        SplitAmountError: "Інші гаманці мають платити менше, ніж уся сума витрати.",
        CategoryNotFoundError: "Такої категорії немає.",
        InvalidDateError: "Дата не може бути в майбутньому чи раніше 2000 року.",
        InvalidNoteError: f"Нотатка має містити не більше {NOTE_MAX_LENGTH} символів.",
    },
    commands={
        "wallets": "Гаманці",
        "categories": "Категорії",
        "language": "Мова",
        "cancel": "Скасувати поточну дію",
    },
)

EN = Texts(
    menu_wallets="👛 Wallets",
    menu_categories="🗂 Categories",
    menu_language="🌐 Language",
    menu_invitations="✉️ Invitations",
    add_wallet="➕ Add a wallet",
    archived_wallets="🗄 Archive ({count})",
    archive="🗄 Archive",
    restore="↩️ Restore",
    back="« Back",
    cancel="Cancel",
    zero_balance="Start from zero",
    create_invitation="➕ Create an invitation",
    cancel_invitation="🚫 Cancel the invitation",
    open_invitation="🔗 No. {number}, valid until {date}",
    welcome=(
        "Hi! I'm hroshyky, an expense tracker.\n\n"
        "Start with a wallet: add a card or cash and tell me how much is there now."
    ),
    welcome_back="Welcome back! Choose what to do.",
    became_owner="You are now an owner of the bot and can invite people.",
    invite_only="The bot is invite-only for now. Please open it with your invitation link.",
    press_start="Send /start to begin.",
    choose_language="Choose a language:",
    language_changed="Done, I'll write in English now.",
    wallets="Your wallets:",
    no_wallets="You have no wallets yet. Add the first one.",
    archived_title="Archived wallets:",
    no_archived="The archive is empty.",
    wallet_details="{wallet}\n\nBalance: {balance}",
    archived_mark="Archived",
    ask_name="What should the wallet be called? For example: Tatra, Mono, Cash.",
    ask_type="What kind of wallet is it?",
    ask_currency="Which currency is it in?",
    ask_opening_balance="How much is there now? For example: 1250,50. Use a minus for debt.",
    bad_amount="I can't read that amount. Send a number, for example 1250,50.",
    wallet_created="Wallet added.",
    categories="Your categories:",
    invitations=f"Each invitation lets one person in and works for {LIFETIME.days} days.",
    joined="Joined:",
    invitation_details=(
        "Invitation No. {number}, valid until {date}. Send this link to one person:\n\n{link}"
    ),
    cancelled="Cancelled.",
    not_understood="I don't understand. Use the buttons below.",
    outdated_button="This button no longer works. Open the menu again.",
    unexpected_error="Something went wrong. Please try again.",
    wallet_types={
        WalletType.CARD: "💳 Card",
        WalletType.CASH: "💵 Cash",
        WalletType.OTHER: "👛 Other",
    },
    category_names={
        C.GROCERIES: "🛒 Groceries",
        C.VEGETABLES: "Vegetables",
        C.FRUIT: "Fruit",
        C.MEAT_AND_FISH: "Meat and fish",
        C.DAIRY: "Dairy",
        C.BREAD: "Bread and pastry",
        C.SWEETS: "Sweets",
        C.DRINKS: "Drinks",
        C.DRUGSTORE: "🧴 Drugstore",
        C.HOUSEHOLD: "🏠 Household",
        C.EATING_OUT: "🍽 Eating out",
        C.CLOTHES: "👕 Clothes",
        C.HOUSING: "🔑 Housing and utilities",
        C.SUBSCRIPTIONS: "📱 Phone and subscriptions",
        C.TRANSPORT: "🚌 Transport",
        C.HEALTH: "💊 Health",
        C.LEISURE: "🎬 Leisure",
        C.OTHER: "📦 Other",
    },
    errors={
        WalletNotFoundError: "There is no such wallet.",
        WalletNameTakenError: "You already have a wallet with this name. Choose another one.",
        InvalidWalletNameError: f"A name must be 1 to {NAME_MAX_LENGTH} characters long.",
        InvalidInvitationError: (
            "This invitation no longer works: it was used, cancelled or has expired. "
            "Please ask for a new one."
        ),
        InvitationNotFoundError: "This invitation was already used, cancelled or has expired.",
        OwnerOnlyError: "Only the owner of the bot can invite people.",
        WalletArchivedError: "This wallet is archived. Restore it first.",
        TransactionNotFoundError: "This record no longer exists.",
        InvalidAmountError: "The amount must be more than zero.",
        SameWalletError: "Choose another wallet: this one is already used.",
        DifferentCurrencyError: "An expense can only be split between wallets in one currency.",
        SplitAmountError: "The other wallets must pay less than the whole expense.",
        CategoryNotFoundError: "There is no such category.",
        InvalidDateError: "The date cannot be in the future or before the year 2000.",
        InvalidNoteError: f"A note can have at most {NOTE_MAX_LENGTH} characters.",
    },
    commands={
        "wallets": "Wallets",
        "categories": "Categories",
        "language": "Language",
        "cancel": "Cancel the current action",
    },
)

TEXTS: Mapping[Language, Texts] = {Language.UK: UK, Language.EN: EN}
