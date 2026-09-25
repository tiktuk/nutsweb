# Project Configuration

## Package Management

This project uses `uv` for package management instead of traditional pip.

### Adding Dependencies
When adding new dependencies, use `uv add` instead of `pip install`:

```bash
uv add package-name
```

### Running Django Commands
When running Django management commands, use `uv run`:

```bash
uv run python manage.py makemigrations
uv run python manage.py migrate
uv run python manage.py runserver
```

### Dependency Management
Dependencies are managed in `pyproject.toml`. Always use `uv` to add/remove packages to ensure the lockfile is updated correctly.

## Project Structure

- `django_project/` - Django project settings and configuration
- `nuts/` - Main application with models for shows, hosts, episodes, etc.
- `accounts/` - User authentication
- `pages/` - Static pages
- `scripts/` - Utility scripts

## Key Features

- **Tagging System**: Uses django-taggit for tagging shows and hosts
- **API**: Django Ninja for REST API endpoints
- **Admin**: Django admin with custom configurations
- **Authentication**: django-allauth for user authentication
