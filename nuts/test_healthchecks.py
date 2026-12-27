from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from nutstosoup import NTSAPIError
from nutstosoup.models import Broadcast as NTSBroadcast, BroadcastMedia, Details, Embeds

from nuts import healthchecks
from nuts.models import Broadcast


def make_broadcast(channel="1", episode_alias="ep-1", show_alias="show-1"):
    details = Details(
        status="published",
        updated="",
        name="Show",
        description="Description",
        description_html="",
        external_links=[],
        moods=[],
        genres=[],
        location_short=None,
        location_long=None,
        intensity=None,
        media=BroadcastMedia(
            background_large="https://example.com/bg.jpg",
            background_medium_large="https://example.com/bg.jpg",
            background_medium="https://example.com/bg.jpg",
            background_small="https://example.com/bg.jpg",
            background_thumb="https://example.com/bg.jpg",
            picture_large="https://example.com/large.jpg",
            picture_medium_large="https://example.com/large.jpg",
            picture_medium="https://example.com/medium.jpg",
            picture_small="https://example.com/small.jpg",
            picture_thumb="https://example.com/thumb.jpg",
        ),
        episode_alias=episode_alias,
        show_alias=show_alias,
        broadcast="",
        mixcloud=None,
        audio_sources=[],
        brand={},
        embeds={},
        links=[],
    )
    return NTSBroadcast(
        channel=channel,
        title="Test Broadcast",
        start_time="2025-01-24T07:00:00Z",
        end_time="2025-01-24T09:00:00Z",
        embeds=Embeds(details=details),
        links=[],
        name="Show",
        description="Description",
        show_alias=show_alias,
        episode_alias=episode_alias,
    )


@override_settings(HEALTHCHECKS_PING_URL="https://hc-ping.com/test-uuid")
class HealthchecksPingTests(SimpleTestCase):
    def ping_request(self, **kwargs):
        with patch("nuts.healthchecks.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value.status = 200
            result = healthchecks.ping(**kwargs)
        return result, mock_urlopen.call_args[0][0]

    @override_settings(HEALTHCHECKS_PING_URL="")
    def test_disabled_without_url(self):
        with patch("nuts.healthchecks.urlopen") as mock_urlopen:
            self.assertFalse(healthchecks.ping())
            mock_urlopen.assert_not_called()

    def test_success_ping_is_a_get(self):
        result, request = self.ping_request()
        self.assertTrue(result)
        self.assertEqual(request.full_url, "https://hc-ping.com/test-uuid")
        self.assertEqual(request.get_method(), "GET")

    def test_failure_ping_posts_diagnostics(self):
        result, request = self.ping_request(suffix="fail", body="boom")
        self.assertTrue(result)
        self.assertEqual(request.full_url, "https://hc-ping.com/test-uuid/fail")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.data, b"boom")

    def test_network_error_is_swallowed(self):
        with patch("nuts.healthchecks.urlopen", side_effect=OSError("network down")):
            self.assertFalse(healthchecks.ping())


@override_settings(HEALTHCHECKS_PING_URL="https://hc-ping.com/test-uuid")
class FetchCurrentBroadcastsHealthcheckTests(TestCase):
    command = "nuts.management.commands.fetch_current_broadcasts"

    def setUp(self):
        patcher = patch(
            "nuts.nts.fetch_show",
            side_effect=lambda alias: {
                "show_alias": alias,
                "name": "Show Name",
                "description": "Show description",
                "location_short": "LDN",
                "location_long": "London",
                "brand": {},
            },
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    @patch(f"{command}.healthchecks.ping")
    @patch(f"{command}.get_current_broadcasts")
    def test_pings_success_after_saving(self, mock_fetch, mock_ping):
        mock_fetch.return_value = [make_broadcast()]

        call_command("fetch_current_broadcasts")

        self.assertEqual(Broadcast.objects.count(), 1)
        self.assertEqual(mock_ping.call_args_list[0].args, ("start",))
        self.assertEqual(
            mock_ping.call_args_list[-1].kwargs,
            {"body": "Saved 1 broadcasts (1 new)"},
        )

    @patch(f"{command}.healthchecks.ping")
    @patch(f"{command}.get_current_broadcasts")
    def test_pings_failure_and_exits_non_zero_on_api_error(self, mock_fetch, mock_ping):
        mock_fetch.side_effect = NTSAPIError("Invalid live data format")

        with self.assertRaises(CommandError):
            call_command("fetch_current_broadcasts")

        self.assertEqual(
            mock_ping.call_args_list[-1].args,
            ("fail",),
        )
        self.assertIn(
            "Invalid live data format", mock_ping.call_args_list[-1].kwargs["body"]
        )

    @patch(f"{command}.healthchecks.ping")
    @patch(f"{command}.get_current_broadcasts")
    def test_empty_response_counts_as_failure(self, mock_fetch, mock_ping):
        mock_fetch.return_value = []

        with self.assertRaises(CommandError):
            call_command("fetch_current_broadcasts")

        self.assertEqual(mock_ping.call_args_list[-1].args, ("fail",))

    @patch(f"{command}.healthchecks.ping")
    @patch(f"{command}.get_current_broadcasts")
    def test_unexpected_error_still_pings_failure(self, mock_fetch, mock_ping):
        mock_fetch.side_effect = ValueError("unexpected")

        with self.assertRaises(ValueError):
            call_command("fetch_current_broadcasts")

        self.assertEqual(mock_ping.call_args_list[-1].args, ("fail",))

    @patch(f"{command}.healthchecks.ping")
    @patch(f"{command}.get_current_broadcasts")
    def test_show_name_comes_from_the_show_not_the_episode(self, mock_fetch, mock_ping):
        from nuts.models import Show

        broadcast = make_broadcast(show_alias="dancing-2026")
        broadcast.embeds.details.name = "AN EPISODE NAME"
        mock_fetch.return_value = [broadcast]

        call_command("fetch_current_broadcasts")

        show = Show.objects.get(show_alias="dancing-2026")
        self.assertEqual(show.name, "Show Name")
        self.assertEqual(show.description, "Show description")


class FetchShowBrandsTests(TestCase):
    command = "nuts.management.commands.fetch_show_brands"

    def pages(self, *results):
        responses = []
        for page in results:
            response = MagicMock()
            response.json.return_value = {"results": page}
            responses.append(response)
        return responses

    @patch(f"{command}.requests.get")
    def test_backfills_brand_from_series_listing(self, mock_get):
        from nuts.models import Show

        Show.objects.create(name="Dancing", show_alias="dancing-2026")
        Show.objects.create(name="Sofie K", show_alias="sofie-k")
        mock_get.side_effect = self.pages(
            [
                {"show_alias": "dancing-2026", "brand": {"title": "Supporter Radio"}},
                {"show_alias": "sofie-k", "brand": {}},
            ],
            [],
        )

        call_command("fetch_show_brands")

        self.assertEqual(
            Show.objects.get(show_alias="dancing-2026").brand,
            {"title": "Supporter Radio"},
        )
        self.assertEqual(Show.objects.get(show_alias="sofie-k").brand, {})
        self.assertEqual(mock_get.call_count, 2)

    @patch(f"{command}.requests.get")
    def test_dry_run_does_not_save(self, mock_get):
        from nuts.models import Show

        Show.objects.create(name="Dancing", show_alias="dancing-2026")
        mock_get.side_effect = self.pages(
            [{"show_alias": "dancing-2026", "brand": {"title": "Supporter Radio"}}],
            [],
        )

        call_command("fetch_show_brands", "--dry-run")

        self.assertEqual(Show.objects.get(show_alias="dancing-2026").brand, {})
