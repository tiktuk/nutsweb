from django.core.management.base import BaseCommand
from django.utils import timezone
from nuts.models import Broadcast
from datetime import datetime


class Command(BaseCommand):
    help = "Lists all broadcasts ordered by time with day markers"

    def add_arguments(self, parser):
        parser.add_argument(
            "--channel",
            type=int,
            choices=[1, 2],
            help="Filter broadcasts by channel number (1 or 2)",
        )

    def handle(self, *args, **options):
        queryset = Broadcast.objects.select_related("episode", "channel")

        if options["channel"]:
            queryset = queryset.filter(channel__name=str(options["channel"]))

        broadcasts = queryset.order_by("start_timestamp")

        current_date = None

        for broadcast in broadcasts:
            # Convert timestamps to local time
            local_start = timezone.localtime(broadcast.start_timestamp)
            local_end = timezone.localtime(broadcast.end_timestamp)
            broadcast_date = local_start.date()

            # Add day marker if we're on a new day
            if current_date != broadcast_date:
                current_date = broadcast_date
                self.stdout.write(
                    self.style.NOTICE(f"\n=== {local_start.strftime('%A, %B %d, %Y')} ===\n")
                )

            # Format and display broadcast info
            start_time = local_start.strftime("%H:%M")
            end_time = local_end.strftime("%H:%M")

            self.stdout.write(
                f"{start_time}-{end_time} | "
                f"{broadcast.channel.name} | "
                f"{broadcast.episode.broadcast_title}"
            )
