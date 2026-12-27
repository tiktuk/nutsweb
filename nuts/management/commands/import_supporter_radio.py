import json
from datetime import datetime

from django.core.management.base import BaseCommand

from nuts.models import AudioSource, Episode, Genre, Host, Media, Mood, Show


class Command(BaseCommand):
    help = (
        "Loads the JSON written by export_supporter_radio into this database. "
        "Upserts by alias, so it is safe to run again."
    )

    def add_arguments(self, parser):
        parser.add_argument("path", help="File written by export_supporter_radio")

    def handle(self, *args, **options):
        with open(options["path"], encoding="utf-8") as f:
            data = json.load(f)

        shows = 0
        episodes = 0
        for show_data in data["shows"]:
            show = self.save_show(show_data)
            shows += 1
            for episode_data in show_data["episodes"]:
                if self.save_episode(show, episode_data):
                    episodes += 1

        self.stdout.write(
            self.style.SUCCESS(f"Imported {shows} shows, {episodes} episodes")
        )

    def save_show(self, data):
        fields = {
            "name": data["name"],
            "description": data.get("description", ""),
            "description_html": data.get("description_html", ""),
            "external_links": data.get("external_links") or [],
            "location_short": data.get("location_short", ""),
            "location_long": data.get("location_long", ""),
            "intensity": data.get("intensity"),
            "brand": data.get("brand") or {},
        }
        show, created = Show.objects.get_or_create(
            show_alias=data["show_alias"], defaults=fields
        )
        if not created:
            changed = [f for f, v in fields.items() if getattr(show, f) != v]
            for f in changed:
                setattr(show, f, fields[f])
            if changed:
                show.save(update_fields=changed)

        for host_data in data.get("hosts", []):
            host, _ = Host.objects.get_or_create(
                name=host_data["name"],
                defaults={
                    "bio": host_data.get("bio", ""),
                    "image_url": host_data.get("image_url", ""),
                    "social_links": host_data.get("social_links") or {},
                },
            )
            show.hosts.add(host)
            for tag in host_data.get("tags", []):
                host.tags.add(tag)

        for tag in data.get("tags", []):
            show.tags.add(tag)
        return show

    def save_episode(self, show, data):
        fields = {
            "show": show,
            "broadcast_title": data["broadcast_title"],
            "description": data.get("description", ""),
            "status": data.get("status", "published"),
            "start_timestamp": datetime.fromisoformat(data["start_timestamp"]),
            "end_timestamp": datetime.fromisoformat(data["end_timestamp"]),
            "broadcast": datetime.fromisoformat(data["broadcast"]),
            "mixcloud_url": data.get("mixcloud_url") or "",
            "location_short": data.get("location_short", ""),
            "location_long": data.get("location_long", ""),
            "intensity": data.get("intensity"),
            "external_links": data.get("external_links") or [],
        }
        episode, created = Episode.objects.get_or_create(
            episode_alias=data["episode_alias"], defaults=fields
        )
        if not created:
            changed = [
                f for f, v in fields.items()
                if f != "show" and getattr(episode, f) != v
            ]
            for f in changed:
                setattr(episode, f, fields[f])
            if changed:
                episode.save(update_fields=changed)

        for audio in data.get("audio_sources", []):
            AudioSource.objects.get_or_create(
                episode=episode, url=audio["url"], source=audio["source"]
            )

        for genre_data in data.get("genres", []):
            genre, _ = Genre.objects.get_or_create(
                id=genre_data["id"], defaults={"value": genre_data["value"]}
            )
            episode.genres.add(genre)
        for mood_data in data.get("moods", []):
            mood, _ = Mood.objects.get_or_create(
                id=mood_data["id"], defaults={"value": mood_data["value"]}
            )
            episode.moods.add(mood)

        media_data = data.get("media")
        if media_data:
            Media.objects.get_or_create(episode=episode, defaults=media_data)

        return created
