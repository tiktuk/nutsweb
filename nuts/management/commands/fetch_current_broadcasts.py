from django.core.management.base import BaseCommand, CommandError
from datetime import datetime
from nutstosoup import (
    get_current_broadcasts,
    NTSAPIError,
    NTSAPITimeoutError,
    NTSAPIResponseError,
)
from nuts import healthchecks
from nuts.models import Channel, Show, Episode, Broadcast, Media, Genre, Mood


class Command(BaseCommand):
    help = "Fetches current broadcasts from NTS API and stores them in the database"

    def handle(self, *args, **options):
        healthchecks.ping("start")
        try:
            broadcasts = get_current_broadcasts()

            if not broadcasts:
                raise CommandError("NTS API returned no current broadcasts")

            created_count = self.save_broadcasts(broadcasts)
        except Exception as e:
            message = self.describe_error(e)
            self.stdout.write(self.style.ERROR(message))
            healthchecks.ping("fail", body=message)
            if isinstance(e, NTSAPIError):
                raise CommandError(message) from e
            raise

        healthchecks.ping(
            body=f"Saved {len(broadcasts)} broadcasts ({created_count} new)"
        )

    def save_broadcasts(self, broadcasts):
        created_count = 0

        for broadcast in broadcasts:
            # Get or create channel
            channel, _ = Channel.objects.get_or_create(name=broadcast.channel)

            # Get or create show if we have show data
            show = None
            if broadcast.show_alias:
                show, _ = Show.objects.get_or_create(
                    show_alias=broadcast.show_alias,
                    defaults={
                        "name": broadcast.name or "",
                        "description": broadcast.description or "",
                        "location_short": broadcast.location_short or "",
                        "location_long": broadcast.location_long or "",
                    },
                )

            # Create episode
            start_time = datetime.fromisoformat(
                broadcast.start_time.replace("Z", "+00:00")
            )
            end_time = datetime.fromisoformat(broadcast.end_time.replace("Z", "+00:00"))

            if broadcast.episode_alias:
                episode, created = Episode.objects.get_or_create(
                    episode_alias=broadcast.episode_alias,
                    defaults={
                        "show": show,
                        "broadcast_title": broadcast.title,
                        "start_timestamp": start_time,
                        "end_timestamp": end_time,
                        "broadcast": start_time,
                        "status": "published",
                    },
                )

                # Add genres and moods from broadcast details
                details = broadcast.embeds.details
                if details.genres:
                    for genre_data in details.genres:
                        genre, _ = Genre.objects.get_or_create(
                            id=genre_data.id,
                            defaults={"value": genre_data.value},
                        )
                        episode.genres.add(genre)

                if details.moods:
                    for mood_data in details.moods:
                        mood, _ = Mood.objects.get_or_create(
                            id=mood_data.id,
                            defaults={"value": mood_data.value},
                        )
                        episode.moods.add(mood)

                # Create media using broadcast media details
                if details.media and episode:
                    Media.objects.get_or_create(
                        episode=episode,
                        defaults={
                            "picture_large": details.media.picture_large,
                            "picture_medium_large": details.media.picture_medium_large,
                            "picture_medium": details.media.picture_medium,
                            "picture_small": details.media.picture_small,
                            "picture_thumb": details.media.picture_thumb,
                            "background_large": details.media.background_large,
                            "background_medium_large": details.media.background_medium_large,
                            "background_medium": details.media.background_medium,
                            "background_small": details.media.background_small,
                            "background_thumb": details.media.background_thumb,
                        },
                    )

                # Create broadcast
                broadcast_obj, created = Broadcast.objects.get_or_create(
                    channel=channel,
                    episode=episode,
                    start_timestamp=start_time,
                    end_timestamp=end_time,
                )
                created_count += 1 if created else 0

                status = "Created" if created else "Updated"
                self.stdout.write(
                    self.style.SUCCESS(
                        f"{status} broadcast: Channel {channel.name} - {episode.broadcast_title}"
                    )
                )

        return created_count

    @staticmethod
    def describe_error(e):
        if isinstance(e, NTSAPITimeoutError):
            return "Request timed out"
        if isinstance(e, NTSAPIResponseError):
            return f"API error {e.status_code}: {str(e)}"
        if isinstance(e, NTSAPIError):
            return f"API error: {str(e)}"
        return f"{type(e).__name__}: {str(e)}"
