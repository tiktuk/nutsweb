#!/usr/bin/env bash
#
# Update the running nutsweb deployment. Run as tuk, not root:
#
#   /srv/nutsweb/app/deploy/deploy.sh
#
# It pulls, syncs the venv on the shared interpreter, then runs the two steps
# that must happen as the service user (migrate, collectstatic) and restarts
# the web unit. The fetch timer picks up new code on its next tick.

set -euo pipefail
export PATH=/usr/local/bin:/usr/bin:/bin

APP_DIR=/srv/nutsweb/app
UV_PYTHON_DIR=/opt/uv-python
PY_VERSION=3.13

cd "$APP_DIR"

git pull --ff-only
UV_PYTHON_INSTALL_DIR="$UV_PYTHON_DIR" uv sync --frozen --no-dev --python "$PY_VERSION"

sudo install -m 0644 deploy/nutsweb.service /etc/systemd/system/nutsweb.service
sudo install -m 0644 deploy/nutsweb-fetch.service /etc/systemd/system/nutsweb-fetch.service
sudo install -m 0644 deploy/nutsweb-fetch.timer /etc/systemd/system/nutsweb-fetch.timer
sudo install -m 0644 deploy/nutsweb-backup.service /etc/systemd/system/nutsweb-backup.service
sudo install -m 0644 deploy/nutsweb-backup.timer /etc/systemd/system/nutsweb-backup.timer
sudo systemctl daemon-reload

sudo -u nutsweb bash -c "cd '$APP_DIR' && .venv/bin/python manage.py migrate --noinput"
sudo -u nutsweb bash -c "cd '$APP_DIR' && .venv/bin/python manage.py collectstatic --noinput"

sudo systemctl restart nutsweb.service
systemctl is-active nutsweb.service
