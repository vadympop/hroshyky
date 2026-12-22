#!/usr/bin/env bash
# Encrypted backups of the database. See "Backups" in deploy/README.md.
#
# The server has only the public key, so it can write backups but not read them. The commands that
# read one take the private key from the standard input and never save it.
set -euo pipefail
umask 077
export PGOPTIONS="--client-min-messages=warning"

DIR=/backups
DONE=$DIR/.last-success
KEEP_DAYS=${BACKUP_KEEP_DAYS:-30}
REMOTE=${BACKUP_REMOTE:-}

usage() {
    cat <<'TEXT'
backup now             make a backup and copy it to BACKUP_REMOTE
backup list            list the backups on this server
backup fetch           copy the backups from BACKUP_REMOTE to this server
backup check [NAME]    restore into a temporary database and compare the balances
backup restore NAME    replace the database; NAME can be `latest`
backup rclone ...      run rclone, for example `backup rclone config`
TEXT
}

log() { echo "$(date -u +%FT%TZ) $*" >&2; }
die() { log "$*"; exit 1; }

dump() {
    [[ -n ${BACKUP_RECIPIENT:-} ]] || die "Set BACKUP_RECIPIENT in .env to your public age key"
    local file
    file=$DIR/hroshyky-$(date -u +%Y-%m-%dT%H%M%SZ).dump.age
    # Encrypted on the way, so nothing readable ever gets to the disk.
    if ! pg_dump --format=custom --no-owner | age --recipient "$BACKUP_RECIPIENT" >"$file.part"
    then
        rm -f "$file.part"
        die "The backup failed"
    fi
    mv "$file.part" "$file"
    log "Saved ${file##*/}, $(stat --format=%s "$file") bytes"
    # Only after a new one is there. If backups stop, the old ones stay.
    find "$DIR" -name 'hroshyky-*.dump.age' -mtime "+$KEEP_DAYS" -delete
}

upload() {
    if [[ -z $REMOTE ]]; then
        log "BACKUP_REMOTE is not set, so the backups are only on this server"
        return
    fi
    # Everything that is not there yet, so that a day without a connection is made up for.
    rclone copy "$DIR" "$REMOTE" --include 'hroshyky-*.dump.age'
    rclone delete "$REMOTE" --include 'hroshyky-*.dump.age' --min-age "${KEEP_DAYS}d"
    log "Copied to $REMOTE"
}

# Runs until it succeeds, then waits for the next day (in UTC).
daily() {
    if [[ -e $DONE && $(date -u -r "$DONE" +%F) == $(date -u +%F) ]]; then
        return
    fi
    compgen -G "$DIR/hroshyky-$(date -u +%F)T*.dump.age" >/dev/null || dump
    upload
    touch "$DONE"
}

run() {
    while true; do
        "$0" daily || log "Trying again in 10 minutes"
        sleep 600
    done
}

find_backup() {
    local name=$1
    if [[ $name == latest ]]; then
        name=$(list | tail -n 1)
        [[ -n $name ]] || die "There are no backups in $DIR"
    fi
    [[ -f $DIR/$name ]] || die "There is no $name in $DIR"
    echo "$name"
}

list() { find "$DIR" -name 'hroshyky-*.dump.age' -printf '%f\n' | sort; }

# Restores a backup into a new database.
load() {
    local name=$1 database=$2
    [[ -t 0 ]] && die "Send the private key to the standard input, see deploy/README.md"
    dropdb --if-exists "$database"
    createdb "$database"
    age --decrypt --identity - "$DIR/$name" |
        pg_restore --dbname="$database" --no-owner --exit-on-error
}

balances() {
    psql --dbname="$1" --no-psqlrc --quiet --pset=footer=off --command="
        SELECT w.user_id AS user, w.name AS wallet, w.currency,
            w.opening_balance + coalesce(sum(e.amount), 0) AS balance
        FROM wallets w LEFT JOIN transaction_entries e ON e.wallet_id = w.id
        GROUP BY w.id ORDER BY w.id"
}

check() {
    local name restored current
    name=$(find_backup "${1:-latest}")
    trap 'dropdb --if-exists hroshyky_check' EXIT
    load "$name" hroshyky_check
    restored=$(balances hroshyky_check)
    current=$(balances "$PGDATABASE") || current="(there are no wallets here now)"
    echo "$name can be restored. Its balances:"
    echo "$restored"
    if [[ $restored == "$current" ]]; then
        echo "They are the same as now."
    else
        echo "They are different now, which is right if anything has changed since then:"
        echo "$current"
    fi
}

restore() {
    [[ -n ${1:-} ]] || die "Say which backup: a name from \`backup list\`, or latest"
    local name old users
    name=$(find_backup "$1")
    users=$(psql --dbname=postgres --no-psqlrc -At --command="
        SELECT count(*) FROM pg_stat_activity WHERE datname = '$PGDATABASE'")
    [[ $users == 0 ]] || die "Stop what uses the database first: docker compose stop bot api worker"
    load "$name" hroshyky_restored
    old=${PGDATABASE}_before_$(date -u +%Y%m%d%H%M%S)
    psql --dbname=postgres --no-psqlrc --quiet --single-transaction --set=ON_ERROR_STOP=1 \
        --command="ALTER DATABASE \"$PGDATABASE\" RENAME TO \"$old\"" \
        --command="ALTER DATABASE hroshyky_restored RENAME TO \"$PGDATABASE\""
    echo "Restored $name. Its balances:"
    balances "$PGDATABASE"
    echo "The database from before is kept as $old."
}

command=${1:-}
[[ $# -gt 0 ]] && shift
case $command in
    run | daily | list) "$command" ;;
    now)
        dump
        upload
        ;;
    fetch)
        [[ -n $REMOTE ]] || die "Set BACKUP_REMOTE in .env"
        rclone copy "$REMOTE" "$DIR" --include 'hroshyky-*.dump.age'
        list
        ;;
    check | restore) "$command" "$@" ;;
    # A day and some time to retry.
    healthy) [[ -n $(find "$DONE" -mmin -1560) ]] ;;
    rclone) exec rclone "$@" ;;
    *) usage; [[ $command == help ]] ;;
esac
