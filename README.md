# hroshyky

Personal expense tracker with receipt scanning. A Telegram bot comes first, a web panel later.

Status: the bot records expenses, income and transfers in EUR and UAH wallets, in Ukrainian and
English, reads Slovak receipts by their QR code and sums up each month. People join by invitation.

## Run it

You need Docker and a bot token from [@BotFather](https://t.me/BotFather).

```sh
cp .env.example .env    # fill it in
docker compose up --build -d
curl http://127.0.0.1:8000/health
```

Compose applies the migrations first, then starts the services. The API listens on this machine only.

For a server, with HTTPS and daily encrypted backups, follow [deploy/README.md](deploy/README.md).

### Webhook or polling

The bot receives messages by webhook. Telegram needs a public HTTPS address for that, so put a
reverse proxy in front of the bot, which listens on `127.0.0.1:8080`. With
[Caddy](https://caddyserver.com/docs/automatic-https), which gets the certificate by itself:

```
bot.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Then set `WEBHOOK_URL=https://bot.example.com/telegram`. The bot registers this address with Telegram
each time it starts, and accepts only requests that carry the secret it registered.

Without a public address, for example on your own computer, set `BOT_MODE=polling`. Use a separate
bot token there: switching a bot to polling removes its webhook.

### New users

Nobody can join without an invitation. Create the first one, for yourself, on the server:

```sh
docker compose exec bot python -m hroshyky.bot.owner_link
```

It prints a link that makes whoever opens it an owner, so do not share it. It also works for an
account that already exists. Every link works once and expires after 7 days.

The owner invites other people with the ✉️ Invitations button in the bot, sees there who joined, and
can cancel a link nobody has used yet.

### Entering expenses

Send one line to the bot: an amount, what it was for and, if you like, the wallet.

| Message | What it saves |
| --- | --- |
| `12.5 lunch` | 12,50 from the wallet used last |
| `12.5 lunch cash` | 12,50 from the only cash wallet, or from a wallet called "cash" |
| `600 грн lunch` | 600 from the hryvnia wallet used last |

The bot asks for a category the first time, and uses it again for the same note. The buttons under a
record change the amount, category, wallet, date or note, split an expense between wallets, or delete
the record. Income, transfers and the history are in the menu; ⚖️ in a wallet corrects its balance.

### Receipts

Send a photo of the QR code on a Slovak receipt. The bot gets the receipt from eKasa, the system of
the Financial Administration, and saves the expense with all its items. The code can be a little
curled. If the bot cannot read it, send the photo as a file, or type the `UID` printed near the code.

A shop can take up to 96 hours to report a receipt. Until then the worker asks again, less and less
often, and the bot writes when the receipt appears. The total can be entered in the meantime.

eKasa has no official interface for programs. It is known to block an address for a while after
about 100 lookups, and all users of one server share its address.

### Monthly summary

📊 Summary shows what was spent and received in a month, in euros, and how the spending divides between
categories. The current month is compared with the same days of the month before. Transfers and balance
corrections do not count.

Hryvnias are converted at the official rate of the National Bank of Ukraine for the day of the record.
The worker looks the rate up within a minute and keeps it with the record, so an old month never changes.
Imported expenses keep the value in euros that the file gives.

### Importing old expenses

The bot can import one particular Excel layout, the one its owner used before: a sheet for each month,
titled like `Витрати 2025 Січень`, with a table of purchases and a list of other expenses. Send it the
`.xlsx` file. It shows the total of each month and every row it could not read, asks which wallet is
behind each name in the file, and imports only after you confirm.

The balances of the wallets stay as they are, because the expenses are in the past. Sending the file
again imports only its new rows, and `/import` can delete everything that was imported.

## Layout

| Path | What it is |
| --- | --- |
| `src/hroshyky/bot` | Telegram bot (aiogram, webhook or long polling) |
| `src/hroshyky/api` | HTTP API (FastAPI), only `/health` for now |
| `src/hroshyky/worker` | Background jobs: retries receipt lookups, fills in exchange rates |
| `src/hroshyky/domains` | Business rules and tables, one package each: users, invitations, wallets, categories, transactions, bills, imports, rates, summaries |
| `src/hroshyky/core` | Settings, logging and database access |
| `migrations` | Alembic migrations |
| `deploy` | What only a server needs: HTTPS, backups and how to install them |

## Develop

You need [uv](https://docs.astral.sh/uv/). The tests need PostgreSQL 18 and Redis. They create their
own `hroshyky_test` database, so your development data is safe.

Everyday commands are in the [Makefile](Makefile); `make` lists them. On Windows, install make with
`winget install ezwinports.make`, or run the commands from the Makefile yourself.

Set `DB_PASSWORD=dev` in the environment or in `.env`, then:

```sh
make install
make services     # PostgreSQL and Redis in Docker
make migrate
make check        # lint, types and tests, the same as CI
```

`make services` gives a new database the password `dev`; for another one, use
`make services DB_PASSWORD=...`.

Start one service without Docker with `make api`, `make worker` or `make bot`. The bot also needs
`BOT_TOKEN`, and runs by polling. `REDIS_URL` changes the default address of Redis,
`redis://localhost:6379/0`.

After changing models, create a migration with `make migration m="add wallets"` and read it before
committing.
