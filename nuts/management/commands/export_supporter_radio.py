import json

from django.core.management.base import BaseCommand

from nuts.models import Show


class Command(BaseCommand):
    help = (
        "Writes the Supporter Radio shows and episodes as JSON, for "
        "import_supporter_radio on another database (e.g. the server)."
    )

    def add_arguments(self, parser):
        parser.add_argument("path", help="File to write")
        parser.add_argument(
            "--all-shows",
            action="store_true",
            help="Include every show, not just Supporter Radio",
        )

    def handle(self, *args, **options):
        shows = Show.objects.all() if options["all_shows"] else Show.objects.filter(
            brand__title="Supporter Radio"
        )
        shows = shows.prefetch_related("hosts", "tags")

        data = {"shows": []}
        episode_count = 0
        for show in shows:
            episodes = show.episodes.select_related("media").prefetch_related("genres", "moods", "audio_sources")
            show_data = {
                "show_alias": show.show_alias,
                "name": show.name,
                "description": show.description,
                "description_html": show.description_html,
                "external_links": show.external_links,
                "location_short": show.location_short,
                "location_long": show.location_long,
                "intensity": show.intensity,
                "brand": show.brand,
                "tags": [tag.name for tag in show.tags.all()],
                "hosts": [self.host_data(host) for host in show.hosts.all()],
                "episodes": [],
            }
            for episode in episodes:
                media = getattr(episode, "media", None)
                show_data["episodes"].append(
                    {
                        "episode_alias": episode.episode_alias,
                        "broadcast_title": episode.broadcast_title,
                        "description": episode.description,
                        "status": episode.status,
                        "start_timestamp": episode.start_timestamp.isoformat(),
                        "end_timestamp": episode.end_timestamp.isoformat(),
                        "broadcast": episode.broadcast.isoformat(),
                        "mixcloud_url": episode.mixcloud_url,
                        "location_short": episode.location_short,
                        "location_long": episode.location_long,
                        "intensity": episode.intensity,
                        "external_links": episode.external_links,
                        "genres": [{"id": g.id, "value": g.value} for g in episode.genres.all()],
                        "moods": [{"id": m.id, "value": m.value} for m in episode.moods.all()],
                        "audio_sources": [
                            {"url": a.url, "source": a.source}
                            for a in episode.audio_sources.all()
                        ],
                        "media": self.media_data(media) if media else None,
                    }
                )
                episode_count += 1
            data["shows"].append(show_data)

        with open(options["path"], "w", encoding="utf-8") as f:
            json.dump(data, f)

        self.stdout.write(
            self.style.SUCCESS(
                f"Wrote {len(data['shows'])} shows, {episode_count} episodes to {options['path']}"
            )
        )

    @staticmethod
    def host_data(host):
        return {
            "name": host.name,
            "bio": host.bio,
            "image_url": host.image_url,
            "social_links": host.social_links,
            "tags": [tag.name for tag in host.tags.all()],
        }

    @staticmethod
    def media_data(media):
        fields = [
            "background_large",
            "background_medium_large",
            "background_medium",
            "background_small",
            "background_thumb",
            "picture_large",
            "picture_medium_large",
            "picture_medium",
            "picture_small",
            "picture_thumb",
        ]
        return {field: getattr(media, field) for field in fields}
