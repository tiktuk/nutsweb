import time
from datetime import datetime

import requests
from django.core.management.base import BaseCommand

from nuts import nts
from nuts.models import Episode, FetchState, Genre, Media, Mood, Show

NTS_API = nts.NTS_API
BRAND_TITLE = "Supporter Radio"


def refresh_state_key(show_alias):
    return f"refresh:{show_alias}"


class Command(BaseCommand):
    help = (
        "Backfills Supporter Radio series and their episodes from the NTS API. "
        "fetch_current_broadcasts only sees shows on air, so the older series "
        "are missing. Runs in bounded batches: each run saves at most "
        "--max-pages pages of episodes, then stops; run again to continue "
        "where it left off."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--max-pages",
            type=int,
            default=5,
            help="Maximum episode pages (12 each) to fetch this run (default 5)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Print what would be updated without saving",
        )
        parser.add_argument(
            "--refresh",
            action="store_true",
            help="Walk every page again to fill in episode descriptions and details",
        )
        parser.add_argument(
            "--restart",
            action="store_true",
            help="With --refresh: start over from the first page of every show",
        )

    def handle(self, *args, **options):
        max_pages = options["max_pages"]
        dry_run = options["dry_run"]
        refresh = options["refresh"]

        shows = self.fetch_supporter_radio_shows()
        if not shows:
            self.stdout.write(self.style.WARNING("No Supporter Radio series found"))
            return

        if refresh and options["restart"] and not dry_run:
            FetchState.objects.filter(key__startswith="refresh:").delete()

        pages_fetched = 0
        episodes_saved = 0

        for series in shows:
            show = self.save_show(series, dry_run)

            if pages_fetched >= max_pages:
                continue

            show_pages, show_episodes = self.sync_episodes(
                series["show_alias"], show, max_pages - pages_fetched, dry_run, refresh
            )
            pages_fetched += show_pages
            episodes_saved += show_episodes

        self.stdout.write(
            self.style.SUCCESS(
                f"Saved {episodes_saved} episodes in {pages_fetched} pages this run"
            )
        )

    def save_show(self, series, dry_run):
        if dry_run:
            return Show.objects.filter(show_alias=series["show_alias"]).first()
        return nts.save_show(series)

    def sync_episodes(self, show_alias, show, page_budget, dry_run, refresh=False):
        """Fetch episode pages for a show, starting where the DB left off.

        The API returns episodes newest first, so the number already stored is
        the offset to continue from. `refresh` walks from the start instead, to
        fill in data added later (episode descriptions). Returns
        (pages_fetched, episodes_saved).
        """
        if page_budget <= 0:
            return 0, 0

        first = self.fetch_episode_page(show_alias, 0)
        total = first.get("metadata", {}).get("resultset", {}).get("count", 0)
        stored = (
            Episode.objects.filter(show_id=show.id).count() if show is not None else 0
        )
        if not refresh and stored >= total:
            return 0, 0

        pages_fetched = 0
        episodes_saved = 0
        if refresh:
            state = FetchState.objects.filter(key=refresh_state_key(show_alias)).first()
            offset = state.offset if state else 0
            if offset >= total:
                return 0, 0
        else:
            offset = stored
        page = first

        while pages_fetched < page_budget and offset < total:
            if offset > 0:
                page = self.fetch_episode_page(show_alias, offset)
            results = page.get("results", [])
            if not results:
                break
            for episode_data in results:
                if dry_run:
                    existing = Episode.objects.filter(
                        episode_alias=episode_data.get("episode_alias")
                    ).first()
                    if existing is not None:
                        if (
                            refresh
                            and episode_data.get("description")
                            and existing.description != episode_data["description"]
                        ):
                            self.stdout.write(
                                f"{show_alias}: description -> {episode_data.get('name')}"
                            )
                        continue
                    self.stdout.write(f"{show_alias}: {episode_data.get('name')}")
                    episodes_saved += 1
                elif self.save_episode(show, episode_data):
                    episodes_saved += 1
            offset += len(results)
            pages_fetched += 1
            if refresh and not dry_run:
                # offset == total marks the show as done; --restart refreshes again.
                FetchState.objects.update_or_create(
                    key=refresh_state_key(show_alias),
                    defaults={"offset": offset},
                )

        return pages_fetched, episodes_saved

    def fetch_episode_page(self, show_alias, offset):
        response = requests.get(
            f"{NTS_API}/shows/{show_alias}/episodes?offset={offset}",
            headers={"Accept": "application/json"},
            timeout=15,
        )
        response.raise_for_status()
        time.sleep(0.2)
        return response.json()

    def save_episode(self, show, data):
        episode_alias = data.get("episode_alias")
        if not episode_alias:
            return False
        existing = Episode.objects.filter(episode_alias=episode_alias).first()
        if existing is not None:
            description = data.get("description") or ""
            if description and existing.description != description:
                existing.description = description
                existing.save(update_fields=["description"])
            nts.save_episode_details(existing, data)
            return False

        start = datetime.fromisoformat(data["broadcast"])
        episode = Episode.objects.create(
            show=show,
            episode_alias=episode_alias,
            broadcast_title=(data.get("name") or "")[:255],
            description=data.get("description") or "",
            status=data.get("status") or "published",
            start_timestamp=start,
            end_timestamp=start,
            broadcast=start,
            mixcloud_url=data.get("mixcloud") or "",
        )
        nts.save_episode_details(episode, data)

        for genre in data.get("genres", []):
            episode.genres.add(
                Genre.objects.get_or_create(
                    id=genre["id"], defaults={"value": genre.get("value", "")}
                )[0]
            )
        for mood in data.get("moods", []):
            episode.moods.add(
                Mood.objects.get_or_create(
                    id=mood["id"], defaults={"value": mood.get("value", "")}
                )[0]
            )

        media = data.get("media")
        if media:
            Media.objects.get_or_create(
                episode=episode,
                defaults={
                    "picture_large": media.get("picture_large", ""),
                    "picture_medium_large": media.get("picture_medium_large", ""),
                    "picture_medium": media.get("picture_medium", ""),
                    "picture_small": media.get("picture_small", ""),
                    "picture_thumb": media.get("picture_thumb", ""),
                    "background_large": media.get("background_large", ""),
                    "background_medium_large": media.get("background_medium_large", ""),
                    "background_medium": media.get("background_medium", ""),
                    "background_small": media.get("background_small", ""),
                    "background_thumb": media.get("background_thumb", ""),
                },
            )
        return True

    def fetch_supporter_radio_shows(self):
        shows = []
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
            shows.extend(
                s for s in results if (s.get("brand") or {}).get("title") == BRAND_TITLE
            )
            offset += len(results)
            time.sleep(0.2)
        return shows
