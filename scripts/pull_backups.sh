#!/usr/bin/env bash
#
# Pull the nutsweb database backups from the server to this machine.
#
#   ./scripts/pull_backups.sh                     # into ~/Output/Backup/Nutsweb
#   ./scripts/pull_backups.sh /Volumes/Archive    # into another directory
#   DRY_RUN=1 ./scripts/pull_backups.sh           # show what would transfer
#
# The droplet keeps 14 days; this keeps RETENTION_DAYS (default 30) locally, so
# pulling every few days leaves a longer archive than the server has.
#
# The server needs rsync and read access to /var/backups/nutsweb as the ssh
# user. deploy/install.sh sets both up (the directory is setgid, group tuk).
#
# Env: HOST (default aspas), REMOTE_DIR, RETENTION_DAYS, DRY_RUN, NOTIFY.
# NOTIFY=1 shows a macOS notification when the run finishes; the launchd job
# in scripts/launchd/ sets it.

set -euo pipefail

# launchd (and cron) may hand us a closed stdin, which makes ssh fail with
# "kex_exchange_identification: read: Bad file descriptor".
exec </dev/null

HOST=${HOST:-aspas}
REMOTE_DIR=${REMOTE_DIR:-/var/backups/nutsweb}
DEST=${1:-$HOME/Output/Backup/Nutsweb}
RETENTION_DAYS=${RETENTION_DAYS:-30}
SSH_CMD="ssh -o BatchMode=yes"

notify() {
	[ "${NOTIFY:-0}" = 1 ] || return 0
	command -v osascript >/dev/null 2>&1 || return 0
	osascript -e "display notification \"$1\" with title \"nutsweb backups\"" \
		>/dev/null 2>&1 || true
}

trap 'notify "pull failed — see the log"' ERR

if ! ssh_error=$($SSH_CMD "$HOST" "test -r '$REMOTE_DIR'" 2>&1); then
	echo "error: cannot read $REMOTE_DIR on $HOST as $(id -un)" >&2
	[ -n "$ssh_error" ] && printf '       %s\n' "$ssh_error" >&2
	echo "       re-run deploy/install.sh on the server to set up the backup directory" >&2
	notify "cannot reach $HOST"
	exit 1
fi

mkdir -p "$DEST"

flags=(-av -e "$SSH_CMD")
if [ "${DRY_RUN:-0}" = 1 ]; then
	flags+=(-n)
fi

rsync "${flags[@]}" \
	--include='db-*.sqlite3.gz' --exclude='*' \
	"$HOST:$REMOTE_DIR/" "$DEST/"

if [ "${DRY_RUN:-0}" = 1 ]; then
	exit 0
fi

newest=$(ls -1t "$DEST"/db-*.sqlite3.gz 2>/dev/null | head -1 || true)
if [ -n "$newest" ]; then
	gzip -t "$newest"
	echo "newest: $(basename "$newest"), gzip ok"
fi

find "$DEST" -maxdepth 1 -type f -name 'db-*.sqlite3.gz' \
	-mtime +"$RETENTION_DAYS" -print -delete

count=$(find "$DEST" -maxdepth 1 -type f -name 'db-*.sqlite3.gz' | wc -l | tr -d ' ')
size=$(du -sh "$DEST" | cut -f1)
printf 'local: %s backups in %s (%s)\n' "$count" "$DEST" "$size"
notify "pulled $count backups ($size)"
