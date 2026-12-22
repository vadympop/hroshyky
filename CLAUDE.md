# hroshyky

Personal expense tracker with receipt scanning. Part 1 is a Telegram bot, Part 2 adds a web panel.

- [Requirements](https://claude.ai/artifact/9QTsHhgiYq78RY6U442cVq)
- [Part 1 plan](https://claude.ai/artifact/YVTChUZzdbsBdRwBi1RwUM): seven steps, one pull request each

## Commands

The tests need PostgreSQL 18, Redis and `DB_PASSWORD` in the environment; see "Develop" in
[README.md](README.md). They recreate their own `hroshyky_test` database.

```sh
make install
make check                         # lint, types and tests, the same as CI
make test t=tests/bot/test_wallets.py
make format
make migration m="add wallets"
make migrate
```

The [Makefile](Makefile) has the commands behind these names. Its recipes must also work on Windows, so
they use no Unix tools.

Lint, format, types and tests must pass before every push. CI runs the same checks.

## Architecture

- `bot`, `api` and `worker` in `src/hroshyky` are three processes from one package. Keep them thin:
  business rules go in `domains`, which all three can import. `domains` never imports from them.
- `domains/<name>` holds `models`, `repository`, `service`, `enums`, `exceptions` and `consts`. Services
  own the rules and transactions (`async with self._uow`); repositories only query and flush.
- Constants go in the `consts.py` of their package, typed with `Final`: `domains/<name>`, `core`,
  `worker`, and `bot/utils` for the whole bot. Only patterns, and tables built from other code of a
  module, stay in that module.
- Repositories inherit `add`, `add_many` and `delete` from `BaseRepository` in
  `core/database/repository.py`. Tables with a `user_id` inherit from `UserOwned`, and their
  repositories get `get` and `get_many` from `UserOwnedRepository`.
- `Services.from_session(session)` in `domains/services.py` wires everything up. Add new services there.
- Services raise subclasses of `DomainError`. Each needs a text in `Texts.errors`; the bot's
  `ErrorsMiddleware` shows it.
- `core` has settings, logging and the database. Only the bot needs `BOT_TOKEN`, so it has its own
  `BotSettings`.
- Models inherit from `Base` in `core/database`. Import each new models module in
  `domains/models.py`, or Alembic autogenerate will not see it.
- The bot calls the services directly, not through the HTTP API. Its handlers get `services`, `user`
  and `t` (texts in the user's language) from `ContextMiddleware`.
- The bot gets updates by webhook (`bot/webhook.py`); `BOT_MODE=polling` is the alternative. In webhook
  mode an exception that leaves the dispatcher makes Telegram send the update again, so
  `ErrorsMiddleware` handles every error that comes after a handler has started.
- Nobody can join without an invitation, and only accounts with `users.is_owner` can create one. The
  owner's own link comes from `python -m hroshyky.bot.owner_link`. In tests, use `register` from
  `tests/conftest.py` to get an account.
- The root of `bot` holds only what starts the bot; texts, formatting, filters and other helpers are in
  `bot/utils`.
- Bot dialogs are aiogram states kept in Redis for a day (`bot/utils/storage.py`), so their data must be
  JSON: a `Decimal` goes in as text. Tests keep them in memory.
- A handler that waits for typed text uses the `Answer` filter, which leaves out commands and menu
  buttons.
- A transaction has one entry for each wallet it changes, negative when money leaves. A balance is
  the opening balance plus the entries (`WalletsService.balances`) and is never stored.
- A bill is the receipt behind one transaction, with its items. The user can correct the transaction;
  the bill keeps what the receipt says. An item without a category has that of the transaction.
- `BillsService.scan` asks eKasa (`domains/bills/ekasa.py`). A receipt it does not have yet becomes a
  `ReceiptLookup`: the worker retries it, and the bot reports the result (`bot/utils/receipt_news.py`),
  because only the bot has the Telegram token.
- eKasa is unofficial and blocks an address after about 100 lookups: one receipt at a time, and no
  lookups in tests. The `ekasa` fixture in `tests/conftest.py` replaces it.
- `domains/imports` reads the owner's old spreadsheet. An import moves the opening balances, so that
  today's balances stay; `imported_rows` has a key for each row, so that none is imported twice.
- Every entry in hryvnias gets the euro rate of its day in `eur_rate`. The worker fills it in from the
  National Bank of Ukraine (`domains/rates`); until then it is empty. Whatever changes the date or the
  currency of an entry clears it. Tests use the `nbu` fixture instead of the bank.
- `domains/summaries` has no tables. It counts in euros and rounds only when the bot writes them.
- `deploy` has the backups and the setup of a server. `deploy/backup/test.sh` makes a backup and
  restores it; run it after a change there. It needs Docker.
- The bot saves an expense at once and offers corrections after it, so there are no drafts.

## Rules

- Money is `Decimal` in Python and `numeric` in PostgreSQL, never float.
- Every table with user data has `user_id`, and every query on it filters by `user_id`.
- A user is an internal account. The Telegram ID is only one of its linked logins, never the key.
- Every bot text exists in Ukrainian and English, in `bot/utils/texts.py`.
- The bot answers in private chats only.
- Never edit a migration that is already on `main`; add a new one.
- Secrets come from environment variables. Never commit them, and never commit real receipts.
- Code, comments and docs are in English.

## Git

- Branches: `feature/`, `fix/`, `chore/` or `refactor/`, then a short name: `feature/wallets`.
  No part or step numbers.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):
  `feat(bot): add wallet creation`. Types: `feat`, `fix`, `refactor`, `test`, `docs`, `build`, `ci`,
  `chore`. Scopes: `bot`, `api`, `worker`, `db`.
- Commit in small steps: one logical change per commit, with its tests. Never one commit for a whole
  pull request.
- Pull request titles are plain sentences without a type prefix or part number: `Add wallets`.
- No links to Claude chats or sessions in pull requests or commit messages.
