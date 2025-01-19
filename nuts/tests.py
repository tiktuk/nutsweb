from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from .models import Channel, Host, Show, Episode, Broadcast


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
