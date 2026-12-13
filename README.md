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

## Server setup (nginx + HTTPS)

1. Point `nut-too-sweet.tiktuk.net` at the server with an A/AAAA DNS record.
2. Run gunicorn on `127.0.0.1:8000` (for example `docker compose --profile prod up -d`).
3. Install `deploy/nginx.conf` as `/etc/nginx/sites-available/nut-too-sweet.tiktuk.net`,
   symlink it into `/etc/nginx/sites-enabled/`, and reload nginx.
4. Add a certificate: `sudo certbot --nginx -d nut-too-sweet.tiktuk.net`.
5. On the server, set these in `.env`:

   ```
   DEBUG=False
   SECRET_KEY=<real secret>
   ALLOWED_HOSTS=nut-too-sweet.tiktuk.net,localhost,127.0.0.1
   CSRF_TRUSTED_ORIGINS=https://nut-too-sweet.tiktuk.net
   ```

6. Keep port 8000 firewalled/private; nginx should be the only public entry point.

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
