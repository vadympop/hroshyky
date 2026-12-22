#!/usr/bin/env bash
# Makes a backup of invented data, restores it and compares the balances. CI runs it; run it
# yourself with `bash deploy/backup/test.sh`. It uses its own Compose project and removes it.
# With BUILD=no it takes the images that are already there.
set -euo pipefail
cd "$(dirname "$0")/../.."

work=$(mktemp -d)
export COMPOSE_PROJECT_NAME=hroshyky-backup-test COMPOSE_PROFILES=backup
export DB_PASSWORD=test BOT_TOKEN=1:test BACKUP_REMOTE=/config/remote
key=$work/key.txt wrong_key=$work/wrong.txt
# A folder of its own instead of ./backups.
cat >"$work/override.yml" <<YAML
services:
  backup:
    volumes: !override ["backups:/backups", "rclone-config:/config"]
volumes:
  backups:
YAML

compose() { docker compose --file docker-compose.yml --file "$work/override.yml" "$@"; }
backup() { compose run --rm --no-deps -T backup "$@"; }
sql() { compose exec -T db psql -U hroshyky -d hroshyky -At --set=ON_ERROR_STOP=1 --command="$1"; }
total() {
    sql "SELECT sum(amount) + (SELECT sum(opening_balance) FROM wallets) FROM transaction_entries"
}
fail() { echo "FAILED: $*" >&2; exit 1; }
trap 'compose down --volumes --timeout 1 >/dev/null 2>&1; rm -rf "$work"' EXIT

export BACKUP_RECIPIENT=
[[ ${BUILD:-yes} == no ]] || compose build --quiet migrate backup
compose run --rm --no-deps -T --entrypoint age-keygen backup >"$key" 2>/dev/null
compose run --rm --no-deps -T --entrypoint age-keygen backup >"$wrong_key" 2>/dev/null
BACKUP_RECIPIENT=$(sed -n 's/^# public key: //p' "$key")

compose up --quiet-pull --detach --wait db
compose run --rm -T migrate
sql "
    INSERT INTO users (language, is_owner) VALUES ('en', true);
    INSERT INTO wallets (user_id, name, type, currency, opening_balance)
        VALUES (1, 'Картка', 'card', 'EUR', 100), (1, 'Cash', 'cash', 'UAH', 0.10);
    INSERT INTO transactions (user_id, type, date) VALUES (1, 'expense', '2026-01-01');
    INSERT INTO transaction_entries (user_id, transaction_id, wallet_id, amount)
        VALUES (1, 1, 1, -12.34);
"

echo "--- The service makes a backup by itself"
compose up --detach backup
for _ in $(seq 60); do
    compose exec -T backup backup healthy 2>/dev/null && break
    sleep 1
done
compose exec -T backup backup healthy || fail "no backup after a minute"
compose stop --timeout 1 backup
name=$(backup list)
[[ $(compose run --rm --no-deps -T --entrypoint ls backup /config/remote) == "$name" ]] ||
    fail "it was not copied"
[[ $(compose run --rm --no-deps -T --entrypoint head backup -c 21 "/backups/$name") == \
    age-encryption.org/v1 ]] || fail "it is not encrypted"

echo "--- It can be read with the right key only"
backup check <"$key" | tee "$work/check.txt"
grep -q "They are the same as now" "$work/check.txt" || fail "other balances"
! backup check <"$wrong_key" 2>/dev/null || fail "a wrong key was accepted"

echo "--- It brings the balances back"
sql "DELETE FROM transactions; UPDATE wallets SET opening_balance = 0;" >/dev/null
grep -q "They are different now" <<<"$(backup check <"$key")" || fail "no difference was found"
sql "SELECT pg_sleep(8)" >/dev/null &
sleep 1
! backup restore latest <"$key" 2>/dev/null || fail "restored while the database was in use"
wait
backup restore latest <"$key"
[[ $(total) == 87.76 ]] || fail "the balance is $(total)"
[[ $(sql "SELECT count(*) FROM pg_database WHERE datname LIKE 'hroshyky%'") == 2 ]] ||
    fail "a temporary database is left"

echo "--- A backup lost on the server comes back from the remote"
compose run --rm --no-deps -T --entrypoint rm backup "/backups/$name"
[[ $(backup fetch) == "$name" ]] || fail "it was not fetched"

echo "Passed"
