import time

import requests
from django.core.management.base import BaseCommand

from nuts import nts
from nuts.models import FetchState, Show

STATE_KEY = "fetch_shows"


class Command(BaseCommand):
    help = (
        "Refreshes Show name/description/location/brand from the NTS /shows "
        "listing. fetch_current_broadcasts used to name a show after the "
        "episode that was on air, so many stored names are wrong. Runs in "
        "bounded batches and remembers its offset, so run it again to continue."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--max-pages",
            type=int,
            default=10,
            help="Maximum listing pages (12 shows each) to fetch this run (default 10)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Print what would be updated without saving",
        )
        parser.add_argument(
            "--restart",
            action="store_true",
            help="Start from the beginning again",
        )

    def handle(self, *args, **options):
        max_pages = options["max_pages"]
        dry_run = options["dry_run"]

        state, _ = FetchState.objects.get_or_create(key=STATE_KEY)
        if options["restart"]:
            state.offset = 0

        updated = 0
        created = 0
        pages = 0
        offset = state.offset

        while pages < max_pages:
            response = requests.get(
                f"{nts.NTS_API}/shows?offset={offset}",
                headers={"Accept": "application/json"},
                timeout=15,
            )
            response.raise_for_status()
            results = response.json().get("results", [])
            if not results:
                offset = 0
                break

            for data in results:
                existing = Show.objects.filter(show_alias=data["show_alias"]).first()
                fields = nts.show_fields(data)
                if existing is None:
                    created += 1
                elif any(getattr(existing, f) != v for f, v in fields.items()):
                    updated += 1
                    if dry_run:
                        self.stdout.write(
                            f"{data['show_alias']}: {existing.name!r} -> {data.get('name')!r}"
                        )
                else:
                    continue
                if not dry_run:
                    nts.save_show(data)

            offset += len(results)
            pages += 1
            time.sleep(0.2)

        if not dry_run:
            state.offset = offset
            state.save(update_fields=["offset"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Processed {pages} pages: {updated} updated, {created} new"
                + (" (dry run)" if dry_run else f"; next offset {offset}")
            )
        )
