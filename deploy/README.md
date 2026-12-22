# Running hroshyky on a server

Everything runs in Docker Compose on one machine. You need:

- a Linux server with [Docker](https://docs.docker.com/engine/install/);
- a domain name with an A record that points to the server;
- ports 80 and 443 open, and free unless a web server is already there;
- a bot token from [@BotFather](https://t.me/BotFather).

Without a domain the bot can still run: set `BOT_MODE=polling` and leave out the `https` profile.

## Install

1. Make a key pair for the backups **on your own computer**, not on the server. Install
   [age](https://github.com/FiloSottile/age#installation) (on Windows `winget install FiloSottile.age`)
   and run:

   ```sh
   age-keygen -o hroshyky-backup.key
   ```

   It prints the public key, `age1...`. Keep the file in a safe place, such as a password manager.
   Nobody can read the backups without it, and that includes you.

2. On the server:

   ```sh
   git clone https://github.com/vadympop/hroshyky.git
   cd hroshyky
   cp .env.example .env
   chmod 600 .env
   ```

3. Fill in `.env`:

   ```sh
   BOT_TOKEN=...
   DB_PASSWORD=...                  # openssl rand -hex 24
   COMPOSE_PROFILES=https,backup
   DOMAIN=bot.example.com
   WEBHOOK_URL=https://bot.example.com/telegram
   BACKUP_RECIPIENT=age1...
   ```

   If a web server already has ports 80 and 443, leave out `https` and `DOMAIN`, and let that server
   pass the domain to `127.0.0.1:8080`.

4. Start it, and become its owner with the link that the last command prints:

   ```sh
   docker compose up --build -d
   docker compose ps
   docker compose exec bot python -m hroshyky.bot.owner_link
   ```

The server has to reach three addresses: `api.telegram.org`, `ekasa.financnasprava.sk` for receipts and
`bank.gov.ua` for exchange rates. Any answer from them is good, even an error page:

```sh
for host in api.telegram.org ekasa.financnasprava.sk bank.gov.ua; do
    curl -sS -m 10 -o /dev/null -w "$host %{http_code}\n" "https://$host/"
done
```

## Update

```sh
make update
```

It downloads the new version, makes a backup, and starts the new version, which applies its
migrations. Without make, run the commands from the [Makefile](../Makefile).

## Backups

The `backup` service saves the whole database once a day, encrypted, in the folder `backups`, and
deletes backups older than `BACKUP_KEEP_DAYS` (30). `docker compose ps` shows the service as unhealthy
when there has been no backup for more than a day.

### Copies somewhere else

A backup on the same server is lost together with the server. The service copies each one to any
[storage that rclone knows](https://rclone.org/overview/), such as Google Drive, S3 or another server.
Set it up once, and give the storage the name `offsite`:

```sh
docker compose run --rm backup rclone config
```

For Google Drive, answer `n` when it offers to use a web browser, and follow the instructions: the
sign-in happens on your own computer. Then set the folder in `.env`, start the service again and try it:

```sh
BACKUP_REMOTE=offsite:hroshyky
```

```sh
docker compose up -d backup
docker compose exec backup backup now
```

### Checking a backup

Do this once after the installation, and then every few months. Run it on the computer that has the
private key. The key goes through SSH and is never saved on the server:

```sh
ssh server "cd hroshyky && docker compose run --rm -T backup check" < hroshyky-backup.key
```

In PowerShell:

```powershell
Get-Content hroshyky-backup.key | ssh server "cd hroshyky && docker compose run --rm -T backup check"
```

It restores the newest backup into a temporary database and prints the balance of every wallet, from
the backup and from now.

### Restoring

On a new server, install hroshyky first and bring the backups there with
`docker compose run --rm backup fetch`, or copy the files into `backups`. Then, on the server:

```sh
docker compose stop bot api worker
docker compose run --rm backup list
```

From the computer with the key, with a name from the list or `latest`:

```sh
ssh server "cd hroshyky && docker compose run --rm -T backup restore latest" < hroshyky-backup.key
```

And on the server again:

```sh
docker compose up -d
```

The database from before the restore stays under another name, which the command prints. Delete it when
you are sure that you do not need it:

```sh
docker compose exec db dropdb -U hroshyky hroshyky_before_...
```
