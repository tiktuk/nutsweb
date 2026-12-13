#!/usr/bin/env bash
#
# Install nutsweb on the Debian host under a dedicated service user.
# Idempotent: safe to re-run.
#
#   sudo ./deploy/install.sh              # user, dirs, venv, units, nginx (HTTP)
#   sudo ./deploy/install.sh --certbot    # ... then obtain the TLS certificate
#
# Layout it creates:
#   /srv/nutsweb/app       git checkout, .venv and .env   (owned by tuk)
#   /var/lib/nutsweb       db.sqlite3 and staticfiles/     (owned by nutsweb)
#   /opt/uv-python         uv-managed CPython, root-owned and world-readable
#   /etc/systemd/system/   nutsweb.service, nutsweb-fetch.{service,timer}
#
# The service user never owns the code, so a compromised gunicorn cannot
# rewrite it; it only gets /var/lib/nutsweb. Units are copied, not symlinked,
# so a `git pull` cannot change a live unit behind systemd's back.
#
# This script moves /home/tuk/projects/nutsweb to /srv/nutsweb/app, which is
# also where this file is being read from. bash keeps the open descriptor, so
# the move is safe; re-running it from /srv/nutsweb/app/deploy is a no-op.

set -euo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

APP_USER=nutsweb
DEPLOY_USER=tuk
APP_DIR=/srv/nutsweb/app
STATE_DIR=/var/lib/nutsweb
OLD_DIR=/home/tuk/projects/nutsweb
DOMAIN=nut-too-sweet.tiktuk.net
UV_BIN=/usr/local/bin/uv
UV_PYTHON_DIR=/opt/uv-python
PY_VERSION=3.13

say() { printf '\n== %s\n' "$*"; }

if [ "$(id -u)" -ne 0 ]; then
	echo "error: must run as root (sudo $0)" >&2
	exit 1
fi

say "service user: $APP_USER"
if ! id -u "$APP_USER" >/dev/null 2>&1; then
	useradd --system --user-group --no-create-home \
		--home-dir /srv/nutsweb --shell /usr/sbin/nologin \
		--comment "nutsweb service" "$APP_USER"
fi
getent passwd "$APP_USER"

say "journal access for $DEPLOY_USER"
# The units log as $APP_USER, so the deploy user needs this group to read them
# with journalctl -u nutsweb / -u nutsweb-fetch.
if ! id -nG "$DEPLOY_USER" | grep -qw systemd-journal; then
	usermod -aG systemd-journal "$DEPLOY_USER"
	echo "added $DEPLOY_USER to systemd-journal; log out and back in to use it"
fi

say "quiesce the old units"
systemctl disable --now nutsweb-fetch.timer >/dev/null 2>&1 || true
systemctl stop nutsweb-fetch.service >/dev/null 2>&1 || true
for unit in nutsweb-fetch.service nutsweb-fetch.timer nutsweb.service; do
	if [ -L "/etc/systemd/system/$unit" ]; then
		echo "removing symlinked unit /etc/systemd/system/$unit"
		rm -f "/etc/systemd/system/$unit"
	fi
done
systemctl daemon-reload

say "directories"
install -d -m 0755 -o root -g root /srv/nutsweb
install -d -m 0750 -o "$APP_USER" -g "$APP_USER" "$STATE_DIR"

say "checkout: $OLD_DIR -> $APP_DIR"
if [ ! -d "$APP_DIR" ]; then
	if [ ! -d "$OLD_DIR" ]; then
		echo "error: neither $APP_DIR nor $OLD_DIR exists" >&2
		exit 1
	fi
	mv "$OLD_DIR" "$APP_DIR"
fi
chown -R "$DEPLOY_USER:$DEPLOY_USER" "$APP_DIR"
chmod 0755 "$APP_DIR"

say ".env"
ENV_FILE=$APP_DIR/.env
if [ ! -f "$ENV_FILE" ]; then
	echo "error: $ENV_FILE is missing; create it from .env.production.example" >&2
	exit 1
fi
set_env() { # key value
	local key=$1 val=$2
	if grep -q "^${key}=" "$ENV_FILE"; then
		sed -i "s|^${key}=.*|${key}=${val}|" "$ENV_FILE"
	else
		printf '%s=%s\n' "$key" "$val" >>"$ENV_FILE"
	fi
}
set_env DEBUG False
set_env ALLOWED_HOSTS "$DOMAIN,localhost,127.0.0.1"
set_env CSRF_TRUSTED_ORIGINS "https://$DOMAIN"
set_env DATABASE_URL "sqlite:///$STATE_DIR/db.sqlite3"
set_env STATIC_ROOT "$STATE_DIR/staticfiles"
chown "$DEPLOY_USER:$APP_USER" "$ENV_FILE"
chmod 0640 "$ENV_FILE"
grep -E '^(DEBUG|ALLOWED_HOSTS|CSRF_TRUSTED_ORIGINS|DATABASE_URL|STATIC_ROOT)=' "$ENV_FILE"

say "database and static files"
if [ -f "$APP_DIR/db.sqlite3" ] && [ ! -f "$STATE_DIR/db.sqlite3" ]; then
	mv "$APP_DIR/db.sqlite3" "$STATE_DIR/db.sqlite3"
fi
if [ -d "$APP_DIR/staticfiles" ] && [ ! -d "$STATE_DIR/staticfiles" ]; then
	mv "$APP_DIR/staticfiles" "$STATE_DIR/staticfiles"
fi
install -d -m 0750 -o "$APP_USER" -g "$APP_USER" "$STATE_DIR/staticfiles"
# mv keeps the original owner on the whole tree; collectstatic --clear runs as
# $APP_USER and must be able to delete it, so hand it over recursively.
chown -R "$APP_USER:$APP_USER" "$STATE_DIR"
if [ -f "$STATE_DIR/db.sqlite3" ]; then
	chmod 0640 "$STATE_DIR/db.sqlite3"
fi
ls -la "$STATE_DIR"

say "uv"
if [ ! -x "$UV_BIN" ]; then
	curl -LsSf https://astral.sh/uv/install.sh |
		env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh
fi
"$UV_BIN" --version
install -d -m 0755 "$UV_PYTHON_DIR"
UV_PYTHON_INSTALL_DIR=$UV_PYTHON_DIR "$UV_BIN" python install "$PY_VERSION"

say "dependencies (as $DEPLOY_USER)"
# The server's old uv 0.5.20 rewrote uv.lock; restore the committed one.
if ! git -C "$APP_DIR" diff --quiet -- uv.lock; then
	git -C "$APP_DIR" checkout -- uv.lock
fi
# Rebuild on the uv-managed interpreter, not on tuk's linuxbrew Python.
if [ -f "$APP_DIR/.venv/pyvenv.cfg" ] &&
	! grep -q "^home = $UV_PYTHON_DIR/" "$APP_DIR/.venv/pyvenv.cfg"; then
	rm -rf "$APP_DIR/.venv"
fi
sudo -u "$DEPLOY_USER" -H env UV_PYTHON_INSTALL_DIR="$UV_PYTHON_DIR" \
	bash -c "cd '$APP_DIR' && '$UV_BIN' sync --frozen --no-dev --python $PY_VERSION"
"$APP_DIR/.venv/bin/python" --version

say "migrate and collectstatic (as $APP_USER)"
sudo -u "$APP_USER" -H env PYTHONDONTWRITEBYTECODE=1 \
	bash -c "cd '$APP_DIR' && .venv/bin/python manage.py migrate --noinput"
sudo -u "$APP_USER" -H env PYTHONDONTWRITEBYTECODE=1 \
	bash -c "cd '$APP_DIR' && .venv/bin/python manage.py collectstatic --noinput --clear"

say "systemd units"
install -m 0644 "$APP_DIR/deploy/nutsweb.service" /etc/systemd/system/nutsweb.service
install -m 0644 "$APP_DIR/deploy/nutsweb-fetch.service" /etc/systemd/system/nutsweb-fetch.service
install -m 0644 "$APP_DIR/deploy/nutsweb-fetch.timer" /etc/systemd/system/nutsweb-fetch.timer
install -m 0644 "$APP_DIR/deploy/nutsweb-backup.service" /etc/systemd/system/nutsweb-backup.service
install -m 0644 "$APP_DIR/deploy/nutsweb-backup.timer" /etc/systemd/system/nutsweb-backup.timer

say "backup directory"
# Group $DEPLOY_USER + setgid, so the nightly backups are readable by the deploy
# user (for `scripts/pull_backups.sh` from another machine) and writable only by
# the service user.
install -d -m 2750 -o "$APP_USER" -g "$DEPLOY_USER" /var/backups/nutsweb
find /var/backups/nutsweb -maxdepth 1 -type f -name 'db-*.sqlite3.gz' \
	-exec chgrp "$DEPLOY_USER" {} + -exec chmod 0640 {} +
# rsync is not part of a minimal Debian install; the pull script needs it.
if ! command -v rsync >/dev/null; then
	apt-get install -y rsync
fi

systemctl daemon-reload
systemctl enable nutsweb.service nutsweb-fetch.timer nutsweb-backup.timer
# restart, not enable --now: on a re-run the unit is already active and
# enable --now would leave the old process running the old unit.
systemctl restart nutsweb.service
systemctl start nutsweb-fetch.timer
systemctl start nutsweb-backup.timer

say "first backup"
if systemctl start nutsweb-backup.service; then
	journalctl -u nutsweb-backup -n 1 --no-pager -q
else
	echo "warning: the first backup failed; see journalctl -u nutsweb-backup" >&2
fi

say "nginx"
NGINX_SITE=/etc/nginx/sites-available/$DOMAIN
if [ -f "$NGINX_SITE" ]; then
	# certbot rewrites this file in place to add TLS; never clobber it.
	echo "keeping existing $NGINX_SITE"
else
	install -m 0644 "$APP_DIR/deploy/nginx.conf" "$NGINX_SITE"
fi
ln -sfn "$NGINX_SITE" "/etc/nginx/sites-enabled/$DOMAIN"
nginx -t
systemctl reload nginx

say "smoke test"
code=
for _ in $(seq 1 10); do
	code=$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $DOMAIN" http://127.0.0.1/ || true)
	# 200 before certbot, 301 once it redirects to HTTPS.
	case "$code" in 2*|3*) break ;; esac
	sleep 1
done
echo "GET / (Host: $DOMAIN) -> ${code:-no answer}"
systemctl is-active nutsweb.service
systemctl list-timers nutsweb-fetch.timer --no-pager | head -3

if [ "${1:-}" = "--certbot" ]; then
	say "certificate"
	if ! getent ahostsv4 "$DOMAIN" >/dev/null; then
		echo "error: $DOMAIN does not resolve; add the A record first" >&2
		exit 1
	fi
	certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --redirect
fi

cat <<EOF

Next:
  - DNS: $DOMAIN must have an A record pointing at this host, then
      sudo $APP_DIR/deploy/install.sh --certbot
  - logs: journalctl -u nutsweb -f   /   journalctl -u nutsweb-fetch
  - updates: $APP_DIR/deploy/deploy.sh   (as $DEPLOY_USER)
  - backups: /var/backups/nutsweb, nightly at 03:30 (journalctl -u nutsweb-backup)
  - the old /home/tuk/projects/nutsweb is gone; this checkout now lives in
    $APP_DIR
EOF
