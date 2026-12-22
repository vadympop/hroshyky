"""Every text the bot shows. A text missing in one language is a type error."""

from collections.abc import Mapping
from dataclasses import dataclass

from hroshyky.core.exceptions import DomainError
from hroshyky.domains.categories.enums import DefaultCategory as C
from hroshyky.domains.categories.exceptions import CategoryNotFoundError
from hroshyky.domains.imports.exceptions import NoExchangeRateError, UnreadableFileError
from hroshyky.domains.imports.workbook import ReviewReason
from hroshyky.domains.invitations.exceptions import (
    InvalidInvitationError,
    InvitationNotFoundError,
    OwnerOnlyError,
)
from hroshyky.domains.invitations.service import LIFETIME
from hroshyky.domains.transactions.enums import TransactionType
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
    menu_expense: str
    menu_income: str
    menu_transfer: str
    menu_history: str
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
    set_balance: str
    create_invitation: str
    cancel_invitation: str
    open_invitation: str
    edit_amount: str
    edit_category: str
    edit_wallet: str
    split: str
    edit_date: str
    edit_note: str
    remove_note: str
    delete: str
    today: str
    yesterday: str
    newer: str
    older: str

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
    ask_balance: str
    balance_changed: str
    balance_was_right: str

    # Expenses and income
    ask_expense: str
    ask_income: str
    bad_entry: str
    no_wallet_in_currency: str
    saved: str
    deleted: str
    no_category: str
    history: str
    no_history: str
    ask_new_amount: str
    ask_category: str
    ask_wallet: str
    no_other_wallet: str
    ask_split_wallet: str
    no_wallet_to_split: str
    ask_split_amount: str
    ask_date: str
    bad_date: str
    ask_note: str

    # Transfers
    transfer_needs_wallets: str
    ask_source: str
    ask_target: str
    ask_transfer_amount: str
    ask_received: str

    # Import from Excel
    run_import: str
    undo_import: str
    ask_import_file: str
    nothing_to_import: str
    import_found: str
    import_total: str
    import_left_out: str
    import_income: str
    ask_import_default_wallet: str
    ask_import_wallet: str
    import_no_name: str
    confirm_import: str
    imported: str
    ask_undo_import: str
    import_undone: str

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
    transaction_types: Mapping[TransactionType, str]
    review_titles: Mapping[ReviewReason, str]
    category_names: Mapping[C, str]
    errors: Mapping[type[DomainError], str]
    commands: Mapping[str, str]


UK = Texts(
    menu_expense="➖ Витрата",
    menu_income="➕ Дохід",
    menu_transfer="🔁 Переказ",
    menu_history="📋 Історія",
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
    set_balance="⚖️ Уточнити баланс",
    create_invitation="➕ Створити запрошення",
    cancel_invitation="🚫 Скасувати запрошення",
    open_invitation="🔗 №{number}, діє до {date}",
    edit_amount="💶 Сума",
    edit_category="🗂 Категорія",
    edit_wallet="👛 Гаманець",
    split="➗ Розділити",
    edit_date="📅 Дата",
    edit_note="📝 Нотатка",
    remove_note="Прибрати нотатку",
    delete="🗑 Видалити",
    today="Сьогодні",
    yesterday="Учора",
    newer="« Новіші",
    older="Старіші »",
    welcome=(
        "Привіт! Я hroshyky, записник витрат.\n\n"
        "Почніть із гаманця: додайте картку або готівку й вкажіть, скільки там зараз. "
        "Потім просто надсилайте витрати, наприклад: 12,50 обід."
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
    ask_balance="Скільки насправді зараз у гаманці {wallet}? Я запишу різницю як уточнення.",
    balance_changed="Баланс уточнено.",
    balance_was_right="Баланс уже був правильний.",
    ask_expense=(
        "Скільки ви витратили й на що? Наприклад: 12,50 обід.\n\n"
        "Гаманець можна дописати в кінці: 12,50 обід готівка."
    ),
    ask_income="Скільки ви отримали й звідки? Наприклад: 900 зарплата.",
    bad_entry="Не можу прочитати суму. Почніть із числа, наприклад: 12,50 обід.",
    no_wallet_in_currency="У вас немає гаманця в цій валюті. Додайте його в «Гаманцях».",
    saved="✅ Записано",
    deleted="🗑 Видалено",
    no_category="🗂 Без категорії",
    history="Останні записи. Натисніть на запис, щоб змінити або видалити його.",
    no_history="Записів ще немає. Надішліть перший, наприклад: 12,50 обід.",
    ask_new_amount="Якою має бути сума?",
    ask_category="Оберіть категорію:",
    ask_wallet="Оберіть гаманець:",
    no_other_wallet="Іншого гаманця немає.",
    ask_split_wallet="Який гаманець заплатив частину?",
    no_wallet_to_split="Немає іншого гаманця в цій валюті.",
    ask_split_amount="Скільки заплатив гаманець {wallet}?",
    ask_date="Коли це було? Оберіть або напишіть дату, наприклад 21.12.",
    bad_date="Не можу прочитати дату. Напишіть день і місяць, наприклад 21.12.",
    ask_note="Напишіть нотатку.",
    transfer_needs_wallets="Для переказу потрібні два гаманці. Додайте ще один у «Гаманцях».",
    ask_source="З якого гаманця переказати? Зняття готівки з картки теж є переказом.",
    ask_target="{source} → ? Оберіть, куди переказати.",
    ask_transfer_amount="{source} → {target}. Скільки {currency} списано з {source}?",
    ask_received="Скільки {currency} надійшло на {target}?",
    run_import="📥 Імпортувати",
    undo_import="🗑 Видалити імпортоване",
    ask_import_file=(
        "Надішліть файл .xlsx із витратами, де кожен аркуш є місяцем. "
        "Перед імпортом я покажу, що в ньому знайшов."
    ),
    nothing_to_import="Усе з цього файлу вже імпортовано.",
    import_found="У файлі є нові записи. Покупок: {purchases}, товарів у них: {items}. "
    "Інших витрат: {expenses}.",
    import_total="Разом: {total}",
    import_left_out="Уже імпортовано раніше й пропущено: {count}.",
    import_income="Рядків із доходами: {count}. Я імпортую лише витрати, тож їх пропускаю.",
    ask_import_default_wallet=(
        "З якого гаманця оплачено витрати, біля яких гаманець не вказано? "
        "Їх {count}, разом {total}."
    ),
    ask_import_wallet="Який гаманець у файлі названо «{name}»? Витрат: {count}, разом {total}.",
    import_no_name="Не вказано",
    confirm_import=(
        "Гаманці з файлу:\n{wallets}\n\n"
        "Імпортувати? Баланси гаманців не зміняться, бо ці витрати вже в минулому."
    ),
    imported=(
        "✅ Імпортовано витрат: {count}. Баланси гаманців не змінилися. "
        "Витрати є в «Історії» під своїми датами."
    ),
    ask_undo_import=(
        "Видалити всі імпортовані витрати разом із вашими виправленнями в них? "
        "Баланси гаманців не зміняться, а файл можна буде імпортувати знову."
    ),
    import_undone="🗑 Видалено імпортованих витрат: {count}. Баланси гаманців не змінилися.",
    categories="Ваші категорії:",
    invitations=f"Кожне запрошення впускає одну людину й діє {LIFETIME.days} днів.",
    joined="Приєдналися:",
    invitation_details=(
        "Запрошення №{number}, діє до {date}. Надішліть це посилання одній людині:\n\n{link}"
    ),
    cancelled="Скасовано.",
    not_understood=(
        "Не розумію. Щоб записати витрату, надішліть, наприклад: 12,50 обід. "
        "Усе інше є на кнопках внизу."
    ),
    outdated_button="Ця кнопка вже не діє. Відкрийте меню ще раз.",
    unexpected_error="Щось пішло не так. Спробуйте ще раз.",
    wallet_types={
        WalletType.CARD: "💳 Картка",
        WalletType.CASH: "💵 Готівка",
        WalletType.OTHER: "👛 Інше",
    },
    transaction_types={
        TransactionType.EXPENSE: "➖ Витрата",
        TransactionType.INCOME: "➕ Дохід",
        TransactionType.TRANSFER: "🔁 Переказ",
        TransactionType.ADJUSTMENT: "⚖️ Уточнення балансу",
    },
    review_titles={
        ReviewReason.NOT_READ: "❗️ Це я не імпортую. Якщо там є витрати, додайте їх вручну:",
        ReviewReason.REPEATED: "Пропускаю, бо ці покупки вже є у файлі з переліком товарів:",
        ReviewReason.DATE_SWAPPED: "Тут переплутано день і місяць, тож я виправляю дату:",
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
        UnreadableFileError: (
            "Не можу прочитати цей файл. Мені потрібна таблиця витрат у форматі .xlsx, "
            "де кожен аркуш — це місяць із заголовком на зразок «Витрати 2025 Січень»."
        ),
        NoExchangeRateError: "У файлі немає курсу євро. Оберіть гаманець у євро.",
    },
    commands={
        "expense": "Додати витрату",
        "income": "Додати дохід",
        "transfer": "Переказ між гаманцями",
        "history": "Історія",
        "wallets": "Гаманці",
        "categories": "Категорії",
        "import": "Імпорт витрат з Excel",
        "language": "Мова",
        "cancel": "Скасувати поточну дію",
    },
)

EN = Texts(
    menu_expense="➖ Expense",
    menu_income="➕ Income",
    menu_transfer="🔁 Transfer",
    menu_history="📋 History",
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
    set_balance="⚖️ Correct the balance",
    create_invitation="➕ Create an invitation",
    cancel_invitation="🚫 Cancel the invitation",
    open_invitation="🔗 No. {number}, valid until {date}",
    edit_amount="💶 Amount",
    edit_category="🗂 Category",
    edit_wallet="👛 Wallet",
    split="➗ Split",
    edit_date="📅 Date",
    edit_note="📝 Note",
    remove_note="Remove the note",
    delete="🗑 Delete",
    today="Today",
    yesterday="Yesterday",
    newer="« Newer",
    older="Older »",
    welcome=(
        "Hi! I'm hroshyky, an expense tracker.\n\n"
        "Start with a wallet: add a card or cash and tell me how much is there now. "
        "Then just send your expenses, for example: 12,50 lunch."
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
    ask_balance="How much is really in {wallet} now? I'll record the difference as a correction.",
    balance_changed="Balance corrected.",
    balance_was_right="The balance was already right.",
    ask_expense=(
        "How much did you spend, and on what? For example: 12,50 lunch.\n\n"
        "You can add the wallet at the end: 12,50 lunch cash."
    ),
    ask_income="How much did you get, and what for? For example: 900 salary.",
    bad_entry="I can't read the amount. Start with a number, for example: 12,50 lunch.",
    no_wallet_in_currency="You have no wallet in this currency. Add one in Wallets.",
    saved="✅ Saved",
    deleted="🗑 Deleted",
    no_category="🗂 No category",
    history="Latest records. Tap one to change or delete it.",
    no_history="There are no records yet. Send the first one, for example: 12,50 lunch.",
    ask_new_amount="What should the amount be?",
    ask_category="Choose a category:",
    ask_wallet="Choose a wallet:",
    no_other_wallet="There is no other wallet.",
    ask_split_wallet="Which wallet paid a part of it?",
    no_wallet_to_split="There is no other wallet in this currency.",
    ask_split_amount="How much did {wallet} pay?",
    ask_date="When was it? Choose or type a date, for example 21.12.",
    bad_date="I can't read that date. Send a day and a month, for example 21.12.",
    ask_note="Send the note.",
    transfer_needs_wallets="A transfer needs two wallets. Add another one in Wallets.",
    ask_source="Which wallet does the money leave? Cash from an ATM is a transfer too.",
    ask_target="{source} → ? Choose where the money goes.",
    ask_transfer_amount="{source} → {target}. How much {currency} leaves {source}?",
    ask_received="How much {currency} arrived in {target}?",
    run_import="📥 Import",
    undo_import="🗑 Delete what was imported",
    ask_import_file=(
        "Send me the .xlsx file with your expenses, where each sheet is a month. "
        "I'll show what I found in it before I import anything."
    ),
    nothing_to_import="Everything in this file is already imported.",
    import_found="The file has new records. Purchases: {purchases}, with {items} items. "
    "Other expenses: {expenses}.",
    import_total="Total: {total}",
    import_left_out="Imported before and left out now: {count}.",
    import_income="Rows with income: {count}. I import only expenses, so I leave them out.",
    ask_import_default_wallet=(
        "Which wallet paid for the expenses that name no wallet? "
        "There are {count} of them, {total} in total."
    ),
    ask_import_wallet="Which wallet does the file call «{name}»? Expenses: {count}, {total}.",
    import_no_name="Not named",
    confirm_import=(
        "Wallets in the file:\n{wallets}\n\n"
        "Import? The balances of your wallets will not change: these expenses are in the past."
    ),
    imported=(
        "✅ Expenses imported: {count}. The balances of your wallets are the same. "
        "You can find the expenses in History, under their dates."
    ),
    ask_undo_import=(
        "Delete all imported expenses, with the corrections you made in them? The balances of "
        "your wallets will not change, and you will be able to import the file again."
    ),
    import_undone="🗑 Imported expenses deleted: {count}. The balances are the same.",
    categories="Your categories:",
    invitations=f"Each invitation lets one person in and works for {LIFETIME.days} days.",
    joined="Joined:",
    invitation_details=(
        "Invitation No. {number}, valid until {date}. Send this link to one person:\n\n{link}"
    ),
    cancelled="Cancelled.",
    not_understood=(
        "I don't understand. To add an expense, send for example: 12,50 lunch. "
        "Everything else is on the buttons below."
    ),
    outdated_button="This button no longer works. Open the menu again.",
    unexpected_error="Something went wrong. Please try again.",
    wallet_types={
        WalletType.CARD: "💳 Card",
        WalletType.CASH: "💵 Cash",
        WalletType.OTHER: "👛 Other",
    },
    transaction_types={
        TransactionType.EXPENSE: "➖ Expense",
        TransactionType.INCOME: "➕ Income",
        TransactionType.TRANSFER: "🔁 Transfer",
        TransactionType.ADJUSTMENT: "⚖️ Balance correction",
    },
    review_titles={
        ReviewReason.NOT_READ: "❗️ I don't import these. If they are expenses, add them by hand:",
        ReviewReason.REPEATED: "Left out, because the file has these purchases item by item:",
        ReviewReason.DATE_SWAPPED: "The day and the month are swapped here, so I correct the date:",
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
        UnreadableFileError: (
            "I can't read this file. I need the .xlsx spreadsheet of expenses, where each sheet "
            "is a month with a title like «Витрати 2025 Січень»."
        ),
        NoExchangeRateError: "The file has no euro rate. Choose a wallet in euros.",
    },
    commands={
        "expense": "Add an expense",
        "income": "Add an income",
        "transfer": "Transfer between wallets",
        "history": "History",
        "wallets": "Wallets",
        "categories": "Categories",
        "import": "Import expenses from Excel",
        "language": "Language",
        "cancel": "Cancel the current action",
    },
)

TEXTS: Mapping[Language, Texts] = {Language.UK: UK, Language.EN: EN}
