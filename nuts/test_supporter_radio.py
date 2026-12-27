from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.test import TestCase

from nuts.models import Episode, Show

COMMAND = "nuts.management.commands.fetch_supporter_radio"


def episode(alias, broadcast):
    return {
        "episode_alias": alias,
        "name": alias,
        "broadcast": broadcast,
        "status": "published",
        "genres": [],
        "moods": [],
        "media": None,
        "mixcloud": None,
    }


SERIES = [
    {"show_alias": "dancing-2026", "name": "Supporter Radio: Dancing", "brand": {"title": "Supporter Radio"}},
    {"show_alias": "summer-of-love-2022", "name": "Supporter Radio: Summer of Love", "brand": {"title": "Supporter Radio"}},
    {"show_alias": "other-series", "name": "Other", "brand": {"title": "Something Else"}},
]


def responder(series, pages):
    """pages maps (show_alias, offset) -> list of episode dicts."""

    def get(url, **kwargs):
        response = MagicMock()
        if "/shows?type=series" in url:
            offset = int(url.split("offset=")[1])
            response.json.return_value = {"results": series if offset == 0 else []}
        elif "/episodes" in url:
            alias = url.split("/shows/")[1].split("/episodes")[0]
            offset = int(url.split("offset=")[1])
            episodes = pages.get((alias, offset), [])
            total = sum(len(v) for (a, _), v in pages.items() if a == alias)
            response.json.return_value = {
                "results": episodes,
                "metadata": {"resultset": {"count": total}},
            }
        else:
            raise AssertionError(f"unexpected url {url}")
        return response

    return get


class FetchSupporterRadioTests(TestCase):

    @patch(f"{COMMAND}.time.sleep")
    @patch(f"{COMMAND}.requests.get")
    def test_saves_supporter_radio_shows_and_episodes(self, mock_get, _sleep):
        mock_get.side_effect = responder(SERIES,
            {
                ("dancing-2026", 0): [episode("ep-1", "2026-09-07T05:00:00+00:00")],
                ("summer-of-love-2022", 0): [episode("ep-2", "2022-09-11T20:00:00+00:00")],
            }
        )

        call_command("fetch_supporter_radio", "--max-pages", "10")

        self.assertEqual(
            set(Show.objects.values_list("show_alias", flat=True)),
            {"dancing-2026", "summer-of-love-2022"},
        )
        self.assertEqual(Episode.objects.count(), 2)
        self.assertEqual(
            Episode.objects.get(episode_alias="ep-2").show.show_alias,
            "summer-of-love-2022",
        )

    @patch(f"{COMMAND}.time.sleep")
    @patch(f"{COMMAND}.requests.get")
    def test_stops_after_max_pages_and_resumes_next_run(self, mock_get, _sleep):
        # 24 episodes for one show: two pages of 12.
        page1 = [episode(f"ep-{i}", f"2022-09-{28 - i:02d}T20:00:00+00:00") for i in range(12)]
        page2 = [episode(f"ep-{i}", f"2022-09-{28 - i:02d}T20:00:00+00:00") for i in range(12, 24)]
        pages = {
            ("dancing-2026", 0): [],
            ("summer-of-love-2022", 0): page1,
            ("summer-of-love-2022", 12): page2,
        }
        mock_get.side_effect = responder(SERIES, pages)

        call_command("fetch_supporter_radio", "--max-pages", "1")
        self.assertEqual(Episode.objects.count(), 12)

        call_command("fetch_supporter_radio", "--max-pages", "1")
        self.assertEqual(Episode.objects.count(), 24)

    @patch(f"{COMMAND}.time.sleep")
    @patch(f"{COMMAND}.requests.get")
    def test_replaces_episode_derived_show_name_with_series_name(self, mock_get, _sleep):
        Show.objects.create(
            name="Soul Shine w/ frecklequeen",
            description="An episode description",
            show_alias="dancing-2026",
            brand={"title": "Supporter Radio"},
        )
        mock_get.side_effect = responder(SERIES, {})

        call_command("fetch_supporter_radio")

        show = Show.objects.get(show_alias="dancing-2026")
        self.assertEqual(show.name, "Supporter Radio: Dancing")
        self.assertEqual(show.description, "")


class FetchShowsTests(TestCase):
    command = "nuts.management.commands.fetch_shows"

    def pages(self, *pages):
        responses = []
        for page in pages:
            response = MagicMock()
            response.json.return_value = {"results": page}
            responses.append(response)
        return responses

    @patch(f"{command}.time.sleep")
    @patch(f"{command}.requests.get")
    def test_updates_show_name_from_listing(self, mock_get, _sleep):
        Show.objects.create(
            name="Soul Shine w/ frecklequeen",
            description="episode description",
            show_alias="dancing-2026",
        )
        mock_get.side_effect = self.pages(
            [
                {
                    "show_alias": "dancing-2026",
                    "name": "Supporter Radio: Dancing",
                    "description": "series description",
                    "brand": {"title": "Supporter Radio"},
                }
            ],
            [],
        )

        call_command("fetch_shows")

        show = Show.objects.get(show_alias="dancing-2026")
        self.assertEqual(show.name, "Supporter Radio: Dancing")
        self.assertEqual(show.description, "series description")

    @patch(f"{command}.time.sleep")
    @patch(f"{command}.requests.get")
    def test_batches_and_resumes_from_saved_offset(self, mock_get, _sleep):
        Show.objects.create(name="old", show_alias="a")
        Show.objects.create(name="old", show_alias="b")
        mock_get.side_effect = self.pages(
            [{"show_alias": "a", "name": "A"}],
            [{"show_alias": "b", "name": "B"}],
            [],
        )

        call_command("fetch_shows", "--max-pages", "1")
        self.assertEqual(Show.objects.get(show_alias="a").name, "A")
        self.assertEqual(Show.objects.get(show_alias="b").name, "old")

        call_command("fetch_shows", "--max-pages", "1")
        self.assertEqual(Show.objects.get(show_alias="b").name, "B")

    @patch(f"{command}.time.sleep")
    @patch(f"{command}.requests.get")
    def test_dry_run_does_not_save(self, mock_get, _sleep):
        Show.objects.create(name="old", show_alias="a")
        mock_get.side_effect = self.pages([{"show_alias": "a", "name": "A"}], [])

        call_command("fetch_shows", "--dry-run")

        self.assertEqual(Show.objects.get(show_alias="a").name, "old")


class EpisodeDescriptionTests(TestCase):
    COMMAND = "nuts.management.commands.fetch_supporter_radio"

    @patch(f"{COMMAND}.time.sleep")
    @patch(f"{COMMAND}.requests.get")
    def test_saves_episode_description(self, mock_get, _sleep):
        pages = {("dancing-2026", 0): [{**episode("ep-1", "2026-09-07T05:00:00+00:00"), "description": "A mix."}]}
        mock_get.side_effect = responder(SERIES, pages)

        call_command("fetch_supporter_radio", "--max-pages", "10")

        self.assertEqual(Episode.objects.get(episode_alias="ep-1").description, "A mix.")

    @patch(f"{COMMAND}.time.sleep")
    @patch(f"{COMMAND}.requests.get")
    def test_refresh_fills_missing_description(self, mock_get, _sleep):
        show = Show.objects.create(show_alias="dancing-2026", name="x")
        Episode.objects.create(
            show=show,
            episode_alias="ep-1",
            broadcast_title="ep-1",
            start_timestamp="2026-09-07T05:00:00+00:00",
            end_timestamp="2026-09-07T05:00:00+00:00",
            broadcast="2026-09-07T05:00:00+00:00",
        )
        pages = {("dancing-2026", 0): [{**episode("ep-1", "2026-09-07T05:00:00+00:00"), "description": "Filled."}]}
        mock_get.side_effect = responder(SERIES, pages)

        call_command("fetch_supporter_radio", "--max-pages", "10", "--refresh")

        self.assertEqual(Episode.objects.get(episode_alias="ep-1").description, "Filled.")



class ExportImportTests(TestCase):
    def test_export_then_import_round_trips(self):
        import json
        import tempfile

        from django.core.management import call_command
        from nuts.models import Episode, Genre, Media, Mood, Show

        show = Show.objects.create(
            name="Supporter Radio: Dancing",
            show_alias="dancing-2026",
            description="series",
            brand={"title": "Supporter Radio"},
        )
        genre = Genre.objects.create(id="genres-jazz-modal", value="Modal")
        mood = Mood.objects.create(id="moods-no-talkin", value="No Talkin")
        episode = Episode.objects.create(
            show=show,
            episode_alias="dancing-2026-ep1",
            broadcast_title="ep1",
            description="desc",
            start_timestamp="2026-09-07T05:00:00+00:00",
            end_timestamp="2026-09-07T05:00:00+00:00",
            broadcast="2026-09-07T05:00:00+00:00",
        )
        episode.genres.add(genre)
        episode.moods.add(mood)
        Media.objects.create(
            episode=episode,
            background_large="bg",
            background_medium_large="bg",
            background_medium="bg",
            background_small="bg",
            background_thumb="bg",
            picture_large="p",
            picture_medium_large="p",
            picture_medium="p",
            picture_small="p",
            picture_thumb="p",
        )

        with tempfile.NamedTemporaryFile(suffix=".json") as f:
            call_command("export_supporter_radio", f.name)
            data = json.load(open(f.name))
            self.assertEqual(data["shows"][0]["episodes"][0]["description"], "desc")

            Episode.objects.all().delete()
            Show.objects.all().delete()
            Genre.objects.all().delete()
            Mood.objects.all().delete()

            call_command("import_supporter_radio", f.name)
            self.assertEqual(Show.objects.count(), 1)
            self.assertEqual(Episode.objects.count(), 1)
            self.assertEqual(Episode.objects.get().description, "desc")
            self.assertEqual(Episode.objects.get().genres.first().value, "Modal")
            self.assertEqual(Episode.objects.get().moods.first().value, "No Talkin")
            self.assertEqual(Show.objects.get().brand["title"], "Supporter Radio")

            # idempotent
            call_command("import_supporter_radio", f.name)
            self.assertEqual(Episode.objects.count(), 1)


class EpisodeDetailsTests(TestCase):
    def test_saves_location_links_and_audio_sources(self):
        from nuts import nts
        from nuts.models import AudioSource

        show = Show.objects.create(show_alias="dancing-2026", name="Dancing")
        episode = Episode.objects.create(
            show=show,
            episode_alias="ep-1",
            broadcast_title="ep-1",
            start_timestamp="2026-09-07T05:00:00+00:00",
            end_timestamp="2026-09-07T05:00:00+00:00",
            broadcast="2026-09-07T05:00:00+00:00",
        )

        nts.save_episode_details(
            episode,
            {
                "location_short": "SEO",
                "location_long": "Seoul",
                "intensity": "50",
                "external_links": ["https://instagram.com/x"],
                "audio_sources": [{"url": "https://soundcloud.com/x", "source": "soundcloud"}],
            },
        )

        episode.refresh_from_db()
        self.assertEqual(episode.location_short, "SEO")
        self.assertEqual(episode.location_long, "Seoul")
        self.assertEqual(episode.intensity, 50)
        self.assertEqual(episode.external_links, ["https://instagram.com/x"])
        self.assertEqual(
            AudioSource.objects.get(episode=episode).url, "https://soundcloud.com/x"
        )
