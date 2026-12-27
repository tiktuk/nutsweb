# Lithium: A Django-Powered Boilerplate
Lithium is a batteries-included Django starter project with everything you need to start coding, including user authentication, static files, default styling, debugging, DRY forms, custom error pages, and more.

> This project was formerly known as _DjangoX_ but was renamed to _Lithium_ in November 2024.

https://github.com/wsvincent/djangox/assets/766418/a73ea730-a7b4-4e53-bf51-aa68f6816d6a

## 👋 Free Newsletter
[Sign up for updates](https://buttondown.com/lithiumsaas) to the free and upcoming premium SaaS version!

## 🚀 Features

- Django 5.1 & Python 3.12
- Installation via [Pip](https://pypi.org/project/pip/) or [Docker](https://www.docker.com/)
- User authentication--log in, sign up, password reset--via [django-allauth](https://github.com/pennersr/django-allauth)
- Static files configured with [Whitenoise](http://whitenoise.evans.io/en/stable/index.html)
- Styling with [Bootstrap v5](https://getbootstrap.com/)
- Debugging with [django-debug-toolbar](https://github.com/jazzband/django-debug-toolbar)
- DRY forms with [django-crispy-forms](https://github.com/django-crispy-forms/django-crispy-forms)
- Custom 404, 500, and 403 error pages

## Table of Contents
* **[Installation](#installation)**
  * [Pip](#pip)
  * [Docker](#docker)
* [Next Steps](#next-steps)
* [Contributing](#contributing)
* [Support](#support)
* [License](#license)

## 📖 Installation
Lithium can be installed via Pip or Docker. To start, clone the repo to your local computer and change into the proper directory.

```
$ git clone https://github.com/wsvincent/lithium.git
$ cd lithium
```

### Pip
You can use [pip](https://pypi.org/project/pip/) to create a fresh virtual environment on either Windows or macOS.

```
# On Windows
$ python -m venv .venv
$ Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
$ .venv\Scripts\Activate.ps1
(.venv) $

# On macOS
$ python -m venv .venv
$ source .venv/bin/activate
(.venv) $
```

Then install all packages hosted in `requirements.txt` and run `migrate` to configure the initial database. The command `createsuperuser` will create a new superuser account for accessing the admin. Execute the `runserver` commandt o start up the local server.

```
(.venv) $ pip install -r requirements.txt
(.venv) $ python manage.py migrate
(.venv) $ python manage.py createsuperuser
(.venv) $ python manage.py runserver
# Load the site at http://127.0.0.1:8000 or http://127.0.0.1:8000/admin for the admin
```

### Docker

Docker is only used for local development. Production runs directly on the
server with `uv` and systemd; see [Server setup](#server-setup-nginx--https).

To use Docker with PostgreSQL as the database update the `DATABASES` section of `django_project/settings.py` to reflect the following:

```python
# django_project/settings.py
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "postgres",
        "USER": "postgres",
        "PASSWORD": "postgres",
        "HOST": "db",  # set in docker-compose.yml
        "PORT": 5432,  # default postgres port
    }
}
```

The `INTERNAL_IPS` configuration in `django_project/settings.py` must be also be updated:

```python
# config/settings.py
# django-debug-toolbar
import socket
hostname, _, ips = socket.gethostbyname_ex(socket.gethostname())
INTERNAL_IPS = [ip[:-1] + "1" for ip in ips]
```

And then proceed to build the Docker image, run the container, and execute the standard commands within Docker.

```
$ docker compose up -d --build
$ docker compose exec web python manage.py migrate
$ docker compose exec web python manage.py createsuperuser
# Load the site at http://127.0.0.1:8000 or http://127.0.0.1:8000/admin for the admin
```

## Monitoring

`manage.py fetch_current_broadcasts` (run by the `nutsweb-fetch.timer` systemd timer) pings
[Healthchecks.io](https://healthchecks.io) after each run, so you get an alert if the fetch stops
working or stops running altogether.

1. Create a check in Healthchecks.io with period 30 minutes (matching the timer) and a grace period
   of 5–10 minutes.
2. Copy the check's ping URL, e.g. `https://hc-ping.com/<uuid>`, into `.env` on the server:

   ```
   HEALTHCHECKS_PING_URL=https://hc-ping.com/<uuid>
   ```

If you only have the project's Ping Key, use the slug form instead, e.g.
`https://hc-ping.com/<ping-key>/nutsweb-fetch` (add `?create=1` to let the first ping create the check).
Leave `HEALTHCHECKS_PING_URL` empty to disable pinging, which is the default for local development.

The command sends `/start` when it begins, a success ping with a short summary when everything was
saved, and `/fail` with the error message when the API call, the empty response or the database
write fails. Failed runs also exit with a non-zero status, so `systemctl status nutsweb-fetch` and
`journalctl -u nutsweb-fetch` show them too.

## GraphQL API

The iOS app's Past Shows tab reads the broadcast archive from a Strawberry GraphQL
endpoint at `/graphql/` (e.g. `http://localhost:8000/graphql/`). It is public and
read-only, so no authentication is required.

Example query:

```bash
curl -X POST http://localhost:8000/graphql/ \
  -H "Content-Type: application/json" \
  -d '{"query":"{ broadcasts(since: \"2026-12-01\") { id startTimestamp channel { name } episode { broadcastTitle show { name } } } }"}'
```

The iOS app uses `http://localhost:8000/graphql/` in Debug builds and
`https://nut-too-sweet.tiktuk.net/graphql/` in Release builds (see `AppConfig.swift`
in the Nuts to Soup app). Debug builds also show a Server menu in the Past Shows
toolbar, so you can switch between localhost and production without rebuilding.

### Supporter Radio

NTS marks Supporter Radio series with a `brand` on the show (`"title": "Supporter Radio"`).
Shows store that JSON in `Show.brand`; `fetch_current_broadcasts` saves it for shows on air,
and `manage.py fetch_show_brands` backfills it for past series from the NTS series listing.

`manage.py fetch_supporter_radio` backfills the older Supporter Radio series and their
episodes (which `fetch_current_broadcasts` never saw because they aired before the
database existed). It is batched and resumable: each run saves at most `--max-pages`
pages of 12 episodes (default 5), then stops; the next run continues from the number of
episodes already stored for each show.

```bash
uv run python manage.py fetch_supporter_radio --dry-run --max-pages 2   # preview
uv run python manage.py fetch_supporter_radio --max-pages 10            # run a batch
uv run python manage.py fetch_supporter_radio --refresh --max-pages 25  # fill in episode descriptions
```

`--refresh` walks episodes from the first one without a description and fills in the
`description` (which `Episode` gained later), in the same bounded batches.

A show's name/description/location/brand come from the NTS show record (`/shows/{alias}`
or the series listing), not from the episode that happens to be on air — the live
payload only carries the episode name. `manage.py fetch_shows` corrects stored shows
whose name was taken from an episode: it walks the `/shows` listing in batches
(`--max-pages`, default 10) and remembers its offset in `FetchState`, so run it again to
continue; `--restart` starts over, `--dry-run` previews.

The `supporterRadioShows` and `supporterRadioEpisodes` fields return only the shows and
episodes with that brand:

```bash
curl -X POST http://localhost:8000/graphql/ \
  -H "Content-Type: application/json" \
  -d '{"query":"{ supporterRadioShows { id name showAlias } }"}'

curl -X POST http://localhost:8000/graphql/ \
  -H "Content-Type: application/json" \
  -d '{"query":"{ supporterRadioEpisodes(limit: 20) { broadcastTitle broadcast show { name } } }"}'
```

## Server setup (dedicated user, nginx + HTTPS)

Production runs directly on the server (no Docker): gunicorn under systemd as a
dedicated `nutsweb` system user on `127.0.0.1:8000`, with nginx in front.

| Path | Owner | Contents |
|---|---|---|
| `/srv/nutsweb/app` | `tuk` | git checkout, `.venv`, `.env` (`0640`, group `nutsweb`) |
| `/var/lib/nutsweb` | `nutsweb` | `db.sqlite3`, `staticfiles/` |
| `/opt/uv-python` | `root` | uv-managed CPython 3.13, shared and world-readable |
| `/etc/systemd/system/` | `root` | `nutsweb.service`, `nutsweb-fetch.{service,timer}` |

The service user owns only runtime state, so a compromised gunicorn cannot
rewrite the code. Both units run as `nutsweb` from the same checkout, which is
what lets them share `db.sqlite3` safely. The units are *copied* into
`/etc/systemd/system/`, never symlinked into the checkout, so a `git pull`
cannot change a live unit without a `daemon-reload`.

1. Point `nut-too-sweet.tiktuk.net` at the server with an A record (and AAAA if
   you use IPv6).
2. On the server, as `tuk`:

   ```
   cd ~/projects/nutsweb        # after install.sh this is /srv/nutsweb/app
   git pull
   sudo deploy/install.sh
   ```

   If `git pull` reports *"There is no tracking information for the current
   branch"*, the checkout has no upstream (for example after a stale remote was
   removed):

   ```
   git remote add origin https://github.com/tiktuk/nutsweb.git
   git pull --set-upstream origin main
   ```

   `install.sh` is idempotent. It creates the `nutsweb` user, moves the
   checkout to `/srv/nutsweb/app`, moves `db.sqlite3` and `staticfiles/` to
   `/var/lib/nutsweb`, installs `uv` plus a shared CPython 3.13 under
   `/opt/uv-python`, rebuilds the venv with `uv sync --frozen --no-dev`, runs
   `migrate` and `collectstatic`, and installs the units and the nginx site.
   It also sets these keys in `.env`:

   ```
   DEBUG=False
   ALLOWED_HOSTS=nut-too-sweet.tiktuk.net,localhost,127.0.0.1
   CSRF_TRUSTED_ORIGINS=https://nut-too-sweet.tiktuk.net
   DATABASE_URL=sqlite:////var/lib/nutsweb/db.sqlite3
   STATIC_ROOT=/var/lib/nutsweb/staticfiles
   ```

   `SECRET_KEY` is left untouched. Note the four slashes in `DATABASE_URL`:
   `sqlite://` plus an absolute path.

3. Once DNS resolves, add the certificate:

   ```
   sudo /srv/nutsweb/app/deploy/install.sh --certbot
   ```

   (equivalent to `sudo certbot --nginx -d nut-too-sweet.tiktuk.net`). certbot
   rewrites the nginx site in place to add TLS and the HTTP redirect. The
   installer only writes that site file when it does not exist, so re-running
   it later will not wipe certbot's TLS block.

Port 8000 is bound to loopback only, so nginx is the sole public entry point
and no firewall rule is needed for the app port.

Logs live in the journal: `journalctl -u nutsweb -f` for gunicorn's access and
error output, `journalctl -u nutsweb-fetch` for the fetch job.

### Deploying updates

```
/srv/nutsweb/app/deploy/deploy.sh
```

It pulls, re-syncs the venv on the shared interpreter, re-installs the units,
runs `migrate` and `collectstatic` as `nutsweb`, and restarts the web unit. The
fetch timer runs the new code on its next tick; `sudo systemctl restart
nutsweb-fetch.timer` if you want to reset the schedule.

### Backups

`nutsweb-backup.timer` runs `deploy/backup_db.py` nightly at 03:30 (and after
boot if a run was missed, e.g. the 04:00 kernel reboot). It uses SQLite's
online backup API, so it is safe while the app and the fetch job are writing;
each copy is checked with `PRAGMA integrity_check`, gzipped into
`/var/backups/nutsweb`, and the last 14 are kept.

```
sudo systemctl start nutsweb-backup.service   # run one now
sudo ls -lh /var/backups/nutsweb
journalctl -u nutsweb-backup
```

Restore:

```
sudo systemctl stop nutsweb.service nutsweb-fetch.timer
gunzip -c /var/backups/nutsweb/db-<stamp>.sqlite3.gz | sudo tee /var/lib/nutsweb/db.sqlite3 >/dev/null
sudo chown nutsweb:nutsweb /var/lib/nutsweb/db.sqlite3
sudo chmod 0640 /var/lib/nutsweb/db.sqlite3
sudo systemctl start nutsweb.service nutsweb-fetch.timer
```

These are local backups: they cover a bad migration or a wrong `DELETE`, not
the loss of the droplet. A DigitalOcean snapshot (or an rsync to another host)
covers that.

To keep a copy off the droplet, run this from your own machine (it needs
`rsync` on the server and read access to `/var/backups/nutsweb`, both set up by
`install.sh`):

```
./scripts/pull_backups.sh                     # into ~/Output/Backup/Nutsweb
./scripts/pull_backups.sh /Volumes/Archive    # into another directory
DRY_RUN=1 ./scripts/pull_backups.sh           # show what would transfer
RETENTION_DAYS=90 ./scripts/pull_backups.sh   # keep 90 days locally
```

It pulls only `db-*.sqlite3.gz`, verifies the newest file's gzip container, and
prunes local copies older than `RETENTION_DAYS` (default 30).

To run it daily with a notification, install the LaunchAgent (the path inside
the plist points at this checkout; edit it if the repo moves):

```
cp scripts/launchd/net.tiktuk.nutsweb.pull-backups.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/net.tiktuk.nutsweb.pull-backups.plist
launchctl kickstart -k gui/$(id -u)/net.tiktuk.nutsweb.pull-backups   # run once now
```

It fires at 09:00 daily (missed runs happen when the Mac wakes), logs to
`~/Library/Logs/nutsweb-pull-backups.log`, and posts a macOS notification
whether the run succeeds or fails (`NOTIFY=1`).

Two macOS gotchas:

- The job needs the ssh key in the agent when it runs. After a reboot, connect
  once (`ssh aspas`) before relying on the schedule, or add
  `AddKeysToAgent yes` and `UseKeychain yes` under `Host aspas`.
- A host firewall such as Little Snitch blocks launchd-spawned `ssh` unless it
  has an allow rule; the tell-tale in the log is
  `kex_exchange_identification: read: Bad file descriptor`.

### Host maintenance

The app runs on a shared Debian 12 host that serves several other sites, so
OS-level upkeep is handled host-wide rather than per project — see
[deploy/server-baseline.md](deploy/server-baseline.md) for how that works and
`deploy/harden.sh` for the settings it applies.

What it means for this project:

- **Updates are automatic.** `unattended-upgrades` installs Debian and security
  packages daily, and the host reboots at 04:00 when a kernel update needs it.
  `apt list --upgradable` returning nothing is the normal state, not a fault.
- **Reboots need no action.** Both units are enabled, so `nutsweb.service` comes
  back on boot and `nutsweb-fetch.timer` fires 10s after boot, then every 30
  minutes.
- **There is one `db.sqlite3`**, in `/var/lib/nutsweb`, shared by both units.
  That is why they run as the same user from the same checkout — keep it that
  way.
- **The venv belongs to the deploy user.** Run `uv sync` as `tuk` (or let
  `deploy.sh` do it); running it as another user leaves files the service
  cannot read.
- **The fetch job is the part that must keep running.** If the site looks stale,
  check `systemctl list-timers nutsweb-fetch.timer` and
  `journalctl -u nutsweb-fetch -n 50` before looking anywhere else.

## Next Steps

- Add environment variables. There are multiple packages but I personally prefer [environs](https://pypi.org/project/environs/).
- Add [gunicorn](https://pypi.org/project/gunicorn/) as the production web server.
- Update the [EMAIL_BACKEND](https://docs.djangoproject.com/en/4.0/topics/email/#module-django.core.mail) and connect with a mail provider.
- Make the [admin more secure](https://opensource.com/article/18/1/10-tips-making-django-admin-more-secure).
- `django-allauth` supports [social authentication](https://django-allauth.readthedocs.io/en/latest/providers.html) if you need that.

I cover all of these steps in tutorials and premium courses over at [LearnDjango.com](https://learndjango.com).

## 🤝 Contributing

Contributions, issues and feature requests are welcome! See [CONTRIBUTING.md](https://github.com/wsvincent/djangox/blob/master/CONTRIBUTING.md).

## ⭐️ Support

Give a ⭐️  if this project helped you!

## License

[The MIT License](LICENSE)
