import json
from datetime import datetime

import strawberry
from django.db.models import Count, Max, Min
from django.utils.timezone import make_aware

from .models import AudioSource, Broadcast, Channel, Episode, Genre, Host, Mood, Show

EPISODE_PREFETCHES = ("genres", "moods", "audio_sources", "show__hosts", "show__tags", "show__hosts__tags")

broadcast_queryset = Broadcast.objects.select_related(
    "episode", "episode__show", "channel"
).prefetch_related(*(f"episode__{p}" for p in EPISODE_PREFETCHES))

episode_queryset = Episode.objects.select_related("show").prefetch_related(*EPISODE_PREFETCHES)


@strawberry.scalar
class JSON:
    @staticmethod
    def serialize(value):
        return json.dumps(value)

    @staticmethod
    def parse_value(value):
        return json.loads(value)


@strawberry.type
class HostType:
    id: int
    name: str
    bio: str
    image_url: str
    social_links: str | None
    tags: list[str]

    @staticmethod
    def from_model(host: Host) -> "HostType":
        return HostType(
            id=host.id,
            name=host.name,
            bio=host.bio,
            image_url=host.image_url,
            social_links=json.dumps(host.social_links) if host.social_links else None,
            tags=[tag.name for tag in host.tags.all()]
        )


@strawberry.type
class ShowType:
    id: int
    name: str
    description: str
    show_alias: str
    external_links: str | None
    location_short: str
    location_long: str
    intensity: int | None
    brand: str | None
    first_broadcast: datetime | None
    last_broadcast: datetime | None
    hosts: list[HostType]
    tags: list[str]

    @staticmethod
    def from_model(show: Show, first_broadcast: datetime | None = None, last_broadcast: datetime | None = None) -> "ShowType":
        return ShowType(
            id=show.id,
            name=show.name,
            description=show.description,
            show_alias=show.show_alias,
            external_links=json.dumps(show.external_links) if show.external_links else None,
            location_short=show.location_short,
            location_long=show.location_long,
            intensity=show.intensity,
            brand=json.dumps(show.brand) if show.brand else None,
            first_broadcast=first_broadcast,
            last_broadcast=last_broadcast,
            hosts=[HostType.from_model(host) for host in show.hosts.all()],
            tags=[tag.name for tag in show.tags.all()]
        )


@strawberry.type
class GenreType:
    id: str
    value: str

    @staticmethod
    def from_model(genre: Genre) -> "GenreType":
        return GenreType(
            id=genre.id,
            value=genre.value
        )


def show_tags(model: type[Genre] | type[Mood], show: Show, limit: int = 3) -> list:
    """The show's most used genres/moods, for episodes NTS didn't tag."""
    return list(
        model.objects.filter(episode__show=show)
        .annotate(uses=Count("episode"))
        .order_by("-uses", "id")[:limit]
    )


def tags_for_episode(
    episode: Episode,
    field: str,
    model: type[Genre] | type[Mood],
    cache: dict,
) -> list:
    """The episode's own tags, falling back to the show's top tags.

    `cache` is per request so the fallback runs at most once per show.
    """
    tags = list(getattr(episode, field).all())
    if tags:
        return tags
    key = (model, episode.show_id)
    if key not in cache:
        cache[key] = show_tags(model, episode.show)
    return cache[key]


@strawberry.type
class MoodType:
    id: str
    value: str

    @staticmethod
    def from_model(mood: Mood) -> "MoodType":
        return MoodType(
            id=mood.id,
            value=mood.value
        )


@strawberry.type
class AudioSourceType:
    url: str
    source: str

    @staticmethod
    def from_model(audio: AudioSource) -> "AudioSourceType":
        return AudioSourceType(url=audio.url, source=audio.source)


@strawberry.type
class EpisodeType:
    id: int
    broadcast_title: str
    description: str
    episode_alias: str
    status: str
    start_timestamp: datetime
    end_timestamp: datetime
    broadcast: datetime
    mixcloud_url: str
    location_short: str
    location_long: str
    intensity: int | None
    external_links: str
    show: ShowType
    genres: list[GenreType]
    moods: list[MoodType]
    audio_sources: list[AudioSourceType]

    @staticmethod
    def from_model(episode: Episode, tag_cache: dict | None = None) -> "EpisodeType":
        tag_cache = {} if tag_cache is None else tag_cache
        return EpisodeType(
            id=episode.id,
            broadcast_title=episode.broadcast_title,
            description=episode.description,
            episode_alias=episode.episode_alias,
            status=episode.status,
            start_timestamp=episode.start_timestamp,
            end_timestamp=episode.end_timestamp,
            broadcast=episode.broadcast,
            mixcloud_url=episode.mixcloud_url,
            location_short=episode.location_short,
            location_long=episode.location_long,
            intensity=episode.intensity,
            external_links=json.dumps(episode.external_links) if episode.external_links else "[]",
            show=ShowType.from_model(episode.show),
            genres=[GenreType.from_model(genre) for genre in tags_for_episode(episode, "genres", Genre, tag_cache)],
            moods=[MoodType.from_model(mood) for mood in tags_for_episode(episode, "moods", Mood, tag_cache)],
            audio_sources=[AudioSourceType.from_model(a) for a in episode.audio_sources.all()],
        )


@strawberry.type
class ChannelType:
    id: int
    name: str

    @staticmethod
    def from_model(channel: Channel) -> "ChannelType":
        return ChannelType(
            id=channel.id,
            name=channel.name
        )


@strawberry.type
class BroadcastType:
    id: int
    start_timestamp: datetime
    end_timestamp: datetime
    episode: EpisodeType
    channel: ChannelType

    @staticmethod
    def from_model(broadcast: Broadcast, tag_cache: dict | None = None) -> "BroadcastType":
        return BroadcastType(
            id=broadcast.id,
            start_timestamp=broadcast.start_timestamp,
            end_timestamp=broadcast.end_timestamp,
            episode=EpisodeType.from_model(broadcast.episode, tag_cache),
            channel=ChannelType.from_model(broadcast.channel)
        )


@strawberry.type
class Query:
    @strawberry.field
    def broadcasts(self, date: str | None = None, since: str | None = None) -> list[BroadcastType]:
        queryset = broadcast_queryset.all()
        
        if date:
            try:
                filter_date = make_aware(datetime.strptime(date, "%Y-%m-%d"))
                queryset = queryset.filter(start_timestamp__date=filter_date.date())
            except ValueError:
                return []
                
        if since:
            try:
                since_date = make_aware(datetime.strptime(since, "%Y-%m-%d"))
                queryset = queryset.filter(start_timestamp__gte=since_date)
            except ValueError:
                return []
                
        tag_cache = {}
        return [BroadcastType.from_model(b, tag_cache) for b in queryset.all()]

    @strawberry.field
    def broadcast(self, broadcast_id: int) -> BroadcastType | None:
        try:
            broadcast = broadcast_queryset.get(id=broadcast_id)
            return BroadcastType.from_model(broadcast)
        except Broadcast.DoesNotExist:
            return None

    @strawberry.field
    def episodes(self) -> list[EpisodeType]:
        tag_cache = {}
        return [EpisodeType.from_model(e, tag_cache) for e in episode_queryset.all()]

    @strawberry.field
    def episode(self, episode_id: int) -> EpisodeType | None:
        try:
            episode = episode_queryset.get(id=episode_id)
            return EpisodeType.from_model(episode)
        except Episode.DoesNotExist:
            return None

    @strawberry.field
    def shows(self) -> list[ShowType]:
        return [ShowType.from_model(s) for s in Show.objects.prefetch_related("hosts", "tags").all()]

    @strawberry.field
    def supporter_radio_shows(self) -> list[ShowType]:
        """Supporter Radio series, newest first (by their latest episode)."""
        shows = (
            Show.objects.filter(brand__title="Supporter Radio")
            .annotate(
                latest_episode=Max("episodes__broadcast"),
                first_broadcast=Min("episodes__broadcast"),
            )
            .prefetch_related("hosts", "tags")
            .order_by("-latest_episode", "name")
        )
        return [
            ShowType.from_model(s, first_broadcast=s.first_broadcast, last_broadcast=s.latest_episode)
            for s in shows
        ]

    @strawberry.field
    def supporter_radio_episodes(self, limit: int | None = 100, show_alias: str | None = None) -> list[EpisodeType]:
        """Supporter Radio episodes, newest first. `show_alias` limits to one
        series; `limit=None` returns all of them."""
        episodes = episode_queryset.filter(show__brand__title="Supporter Radio")
        if show_alias:
            episodes = episodes.filter(show__show_alias=show_alias)
        episodes = episodes.order_by("-broadcast")
        if limit is not None:
            episodes = episodes[:limit]
        tag_cache = {}
        return [EpisodeType.from_model(e, tag_cache) for e in episodes]

    @strawberry.field
    def show(self, show_id: int) -> ShowType | None:
        try:
            show = Show.objects.prefetch_related("hosts", "tags").get(id=show_id)
            return ShowType.from_model(show)
        except Show.DoesNotExist:
            return None

    @strawberry.field
    def hosts(self) -> list[HostType]:
        return [HostType.from_model(h) for h in Host.objects.prefetch_related("tags").all()]

    @strawberry.field
    def host(self, host_id: int) -> HostType | None:
        try:
            host = Host.objects.prefetch_related("tags").get(id=host_id)
            return HostType.from_model(host)
        except Host.DoesNotExist:
            return None


schema = strawberry.Schema(query=Query)
