from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from .models import Channel, Host, Show, Episode, Broadcast, Genre, Mood


class ApiTests(TestCase):
    def setUp(self):
        # Create test data
        self.channel = Channel.objects.create(name="1")
        
        self.host = Host.objects.create(
            name="Test Host",
            bio="Test bio",
            image_url="https://example.com/image.jpg",
            social_links={"twitter": "test"}
        )
        
        self.show = Show.objects.create(
            name="Test Show",
            description="Test description",
            show_alias="test-show",
            external_links=["https://example.com"],
            location_short="LON",
            location_long="London",
            intensity=5
        )
        self.show.hosts.add(self.host)
        
        # Create episodes at different dates for testing date filtering
        self.now = timezone.now()
        self.episode1 = Episode.objects.create(
            show=self.show,
            broadcast_title="Test Episode 1",
            episode_alias="test-episode-1",
            status="published",
            start_timestamp=self.now - timedelta(days=1),
            end_timestamp=self.now - timedelta(days=1) + timedelta(hours=2),
            broadcast=self.now - timedelta(days=1),
            mixcloud_url="https://mixcloud.com/test1"
        )
        
        self.episode2 = Episode.objects.create(
            show=self.show,
            broadcast_title="Test Episode 2",
            episode_alias="test-episode-2",
            status="published",
            start_timestamp=self.now,
            end_timestamp=self.now + timedelta(hours=2),
            broadcast=self.now,
            mixcloud_url="https://mixcloud.com/test2"
        )
        
        self.broadcast1 = Broadcast.objects.create(
            channel=self.channel,
            episode=self.episode1,
            start_timestamp=self.now - timedelta(days=1),
            end_timestamp=self.now - timedelta(days=1) + timedelta(hours=2)
        )
        
        self.broadcast2 = Broadcast.objects.create(
            channel=self.channel,
            episode=self.episode2,
            start_timestamp=self.now,
            end_timestamp=self.now + timedelta(hours=2)
        )

    def test_list_broadcasts(self):
        response = self.client.get("/api/v1.0/broadcasts")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["episode"]["broadcast_title"], "Test Episode 1")

    def test_list_broadcasts_with_date(self):
        date = self.now.strftime("%Y-%m-%d")
        response = self.client.get(f"/api/v1.0/broadcasts?date={date}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["episode"]["broadcast_title"], "Test Episode 2")

    def test_list_broadcasts_with_since(self):
        since = self.now.strftime("%Y-%m-%d")
        response = self.client.get(f"/api/v1.0/broadcasts?since={since}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["episode"]["broadcast_title"], "Test Episode 2")

    def test_list_broadcasts_with_invalid_date(self):
        response = self.client.get("/api/v1.0/broadcasts?date=invalid-date")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_get_broadcast(self):
        response = self.client.get(f"/api/v1.0/broadcasts/{self.broadcast1.id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["episode"]["broadcast_title"], "Test Episode 1")

    def test_get_broadcast_not_found(self):
        response = self.client.get("/api/v1.0/broadcasts/99999")
        self.assertEqual(response.status_code, 404)

    def test_list_episodes(self):
        response = self.client.get("/api/v1.0/episodes")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["broadcast_title"], "Test Episode 2")  # Newest episode first due to ordering
        self.assertEqual(data[1]["broadcast_title"], "Test Episode 1")

    def test_get_episode(self):
        response = self.client.get(f"/api/v1.0/episodes/{self.episode1.id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["broadcast_title"], "Test Episode 1")
        self.assertEqual(data["show"]["name"], "Test Show")

    def test_get_episode_not_found(self):
        response = self.client.get("/api/v1.0/episodes/99999")
        self.assertEqual(response.status_code, 404)

    def test_list_shows(self):
        response = self.client.get("/api/v1.0/shows")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["name"], "Test Show")
        self.assertEqual(len(data[0]["hosts"]), 1)
        self.assertEqual(data[0]["hosts"][0]["name"], "Test Host")

    def test_get_show(self):
        response = self.client.get(f"/api/v1.0/shows/{self.show.id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["name"], "Test Show")
        self.assertEqual(len(data["hosts"]), 1)
        self.assertEqual(data["hosts"][0]["name"], "Test Host")

    def test_get_show_not_found(self):
        response = self.client.get("/api/v1.0/shows/99999")
        self.assertEqual(response.status_code, 404)

    def test_list_hosts(self):
        response = self.client.get("/api/v1.0/hosts")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["name"], "Test Host")

    def test_get_host(self):
        response = self.client.get(f"/api/v1.0/hosts/{self.host.id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["name"], "Test Host")
        self.assertEqual(data["bio"], "Test bio")

    def test_get_host_not_found(self):
        response = self.client.get("/api/v1.0/hosts/99999")
        self.assertEqual(response.status_code, 404)


class GraphQLGenreFallbackTests(TestCase):
    QUERY = "query($id: Int!) { episode(episodeId: $id) { genres { id } } }"

    setUp = ApiTests.setUp

    def genre_ids(self, episode):
        response = self.client.post(
            "/graphql/",
            {"query": self.QUERY, "variables": {"id": episode.id}},
            content_type="application/json",
        )
        return [g["id"] for g in response.json()["data"]["episode"]["genres"]]

    def test_episode_genres_are_returned_as_is(self):
        self.episode1.genres.add(Genre.objects.create(id="genres-jazz-modal", value="Modal"))
        self.assertEqual(self.genre_ids(self.episode1), ["genres-jazz-modal"])

    def test_episode_without_genres_falls_back_to_show_genres(self):
        house = Genre.objects.create(id="genres-housetechno-house", value="House")
        soul = Genre.objects.create(id="genres-soulrhythm-soul", value="Soul")
        self.episode1.genres.add(house, soul)
        other = Episode.objects.create(
            show=self.show,
            broadcast_title="Test Episode 3",
            episode_alias="test-episode-3",
            start_timestamp=self.now,
            end_timestamp=self.now,
            broadcast=self.now,
        )
        other.genres.add(house)
        self.assertEqual(self.genre_ids(self.episode2), ["genres-housetechno-house", "genres-soulrhythm-soul"])

    def test_episode_without_genres_on_show_without_genres(self):
        self.assertEqual(self.genre_ids(self.episode2), [])

    def test_episode_without_moods_falls_back_to_show_moods(self):
        self.episode1.moods.add(Mood.objects.create(id="moods-lean-back", value="LEAN BACK"))
        response = self.client.post(
            "/graphql/",
            {"query": "query($id: Int!) { episode(episodeId: $id) { moods { id } } }", "variables": {"id": self.episode2.id}},
            content_type="application/json",
        )
        self.assertEqual(response.json()["data"]["episode"]["moods"], [{"id": "moods-lean-back"}])


class GraphQLBroadcastsQueryCountTests(TestCase):
    """The Past tab fetches a week of broadcasts in one query; keep the query count
    flat in the number of broadcasts rather than growing per row."""

    QUERY = """
        query($since: String) {
            broadcasts(since: $since) {
                id startTimestamp endTimestamp
                episode { id broadcastTitle show { id name showAlias } genres { id value } moods { id value } }
                channel { id name }
            }
        }
    """

    def setUp(self):
        self.channel = Channel.objects.create(name="1")
        self.show = Show.objects.create(name="Test Show", show_alias="test-show")
        self.host = Host.objects.create(name="Test Host")
        self.show.hosts.add(self.host)
        genre = Genre.objects.create(id="genres-housetechno-house", value="House")
        mood = Mood.objects.create(id="moods-no-talkin", value="No Talkin")
        self.episode = Episode.objects.create(
            show=self.show,
            broadcast_title="Tagged",
            episode_alias="tagged",
            start_timestamp=timezone.now(),
            end_timestamp=timezone.now(),
            broadcast=timezone.now(),
        )
        self.episode.genres.add(genre)
        self.episode.moods.add(mood)
        for i in range(12):
            episode = Episode.objects.create(
                show=self.show,
                broadcast_title=f"Untagged {i}",
                episode_alias=f"untagged-{i}",
                start_timestamp=timezone.now(),
                end_timestamp=timezone.now(),
                broadcast=timezone.now(),
            )
            Broadcast.objects.create(
                channel=self.channel,
                episode=episode,
                start_timestamp=timezone.now() - timedelta(days=1),
                end_timestamp=timezone.now() - timedelta(days=1) + timedelta(hours=1),
            )

    def test_week_of_broadcasts_uses_a_bounded_number_of_queries(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as ctx:
            response = self.client.post(
                "/graphql/",
                {"query": self.QUERY, "variables": {"since": (timezone.now() - timedelta(days=7)).strftime("%Y-%m-%d")}},
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 200)
        broadcasts = response.json()["data"]["broadcasts"]
        self.assertEqual(len(broadcasts), 12)
        # 1 broadcast query + 4 prefetches + 2 fallback tag queries (genre, mood) for the show
        self.assertLessEqual(len(ctx), 8)

    def test_untagged_episodes_still_fall_back_to_show_tags(self):
        response = self.client.post(
            "/graphql/",
            {"query": self.QUERY, "variables": {"since": (timezone.now() - timedelta(days=7)).strftime("%Y-%m-%d")}},
            content_type="application/json",
        )
        broadcasts = response.json()["data"]["broadcasts"]
        fallback_genres = {tuple(g["id"] for g in b["episode"]["genres"]) for b in broadcasts}
        fallback_moods = {tuple(m["id"] for m in b["episode"]["moods"]) for b in broadcasts}
        self.assertEqual(fallback_genres, {("genres-housetechno-house",)})
        self.assertEqual(fallback_moods, {("moods-no-talkin",)})
