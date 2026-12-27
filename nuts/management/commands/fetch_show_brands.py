import time

import requests
from django.core.management.base import BaseCommand

from nuts.models import Show

NTS_API = "https://www.nts.live/api/v2"


class Command(BaseCommand):
    help = (
        "Fetches the NTS brand (e.g. Supporter Radio) for shows already in the "
        "database. fetch_current_broadcasts only sees shows on air, so past "
        "series need this one-off backfill. Reads the series listing, which "
        "carries the brand, rather than one request per show."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Print what would be updated without saving",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        brands = self.fetch_series_brands()
        updated = 0

        for show in Show.objects.filter(show_alias__in=brands).only(
            "id", "show_alias", "brand"
        ):
            brand = brands[show.show_alias]
            if brand == show.brand:
                continue
            updated += 1
            if dry_run:
                self.stdout.write(f"{show.show_alias}: {show.brand} -> {brand}")
            else:
                show.brand = brand
                show.save(update_fields=["brand"])

        self.stdout.write(self.style.SUCCESS(f"Updated {updated} shows"))

    def fetch_series_brands(self):
        brands = {}
        offset = 0
        while True:
            response = requests.get(
                f"{NTS_API}/shows?type=series&offset={offset}",
                headers={"Accept": "application/json"},
                timeout=15,
            )
            response.raise_for_status()
            results = response.json().get("results", [])
            if not results:
                break
            for series in results:
                if series.get("brand"):
                    brands[series["show_alias"]] = series["brand"]
            offset += len(results)
            time.sleep(0.2)
        return brands
