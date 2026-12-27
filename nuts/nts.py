"""Helpers for reading show data from the NTS API."""

import time

import requests

from .models import AudioSource, Episode, Show

NTS_API = "https://www.nts.live/api/v2"


def _get(data, key, default=None):
    """Read a field from a nutstosoup dataclass or a raw JSON dict."""
    if isinstance(data, dict):
        return data.get(key, default)
    return getattr(data, key, default)


def save_episode_details(episode: Episode, data) -> None:
    """Store the episode fields both NTS payloads carry: location, intensity,
    external links and audio sources."""
    intensity = _get(data, "intensity")
    fields = {
        "location_short": (_get(data, "location_short") or "")[:10],
        "location_long": _get(data, "location_long") or "",
        "intensity": int(intensity) if intensity not in (None, "") else None,
        "external_links": _get(data, "external_links") or [],
    }
    changed = [field for field, value in fields.items() if getattr(episode, field) != value]
    for field in changed:
        setattr(episode, field, fields[field])
    if changed:
        episode.save(update_fields=changed)

    for audio in _get(data, "audio_sources") or []:
        url = _get(audio, "url")
        source = _get(audio, "source")
        if url and source:
            AudioSource.objects.get_or_create(
                episode=episode, url=url, source=source
            )


def fetch_show(show_alias: str) -> dict:
    """The NTS show record (name, description, location, brand, type) for an alias."""
    response = requests.get(
        f"{NTS_API}/shows/{show_alias}",
        headers={"Accept": "application/json"},
        timeout=15,
    )
    response.raise_for_status()
    time.sleep(0.2)
    return response.json()


def show_fields(data: dict) -> dict:
    """Show columns from an NTS show record (the /shows listing or /shows/{alias})."""
    return {
        "name": data.get("name") or "",
        "description": data.get("description") or "",
        "description_html": data.get("description_html") or "",
        "external_links": data.get("external_links") or [],
        "location_short": data.get("location_short") or "",
        "location_long": data.get("location_long") or "",
        "brand": data.get("brand") or {},
    }


def save_show(data: dict) -> Show:
    """Create or update a Show from an NTS show record."""
    show, created = Show.objects.get_or_create(
        show_alias=data["show_alias"],
        defaults=show_fields(data),
    )
    if not created:
        fields = show_fields(data)
        changed = [field for field, value in fields.items() if getattr(show, field) != value]
        for field in changed:
            setattr(show, field, fields[field])
        if changed:
            show.save(update_fields=changed)
    return show
