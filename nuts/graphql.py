import json
from datetime import datetime

import strawberry
from django.db.models import Count
from django.utils.timezone import make_aware

from .models import Broadcast, Channel, Episode, Genre, Host, Mood, Show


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
    hosts: list[HostType]
    tags: list[str]

    @staticmethod
    def from_model(show: Show) -> "ShowType":
        return ShowType(
            id=show.id,
            name=show.name,
            description=show.description,
            show_alias=show.show_alias,
            external_links=json.dumps(show.external_links) if show.external_links else None,
            location_short=show.location_short,
            location_long=show.location_long,
            intensity=show.intensity,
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
class EpisodeType:
    id: int
    broadcast_title: str
    episode_alias: str
    status: str
    start_timestamp: datetime
    end_timestamp: datetime
    broadcast: datetime
    mixcloud_url: str
    show: ShowType
    genres: list[GenreType]
    moods: list[MoodType]

    @staticmethod
    def from_model(episode: Episode) -> "EpisodeType":
        return EpisodeType(
            id=episode.id,
            broadcast_title=episode.broadcast_title,
            episode_alias=episode.episode_alias,
            status=episode.status,
            start_timestamp=episode.start_timestamp,
            end_timestamp=episode.end_timestamp,
            broadcast=episode.broadcast,
            mixcloud_url=episode.mixcloud_url,
            show=ShowType.from_model(episode.show),
            genres=[GenreType.from_model(genre) for genre in episode.genres.all() or show_tags(Genre, episode.show)],
            moods=[MoodType.from_model(mood) for mood in episode.moods.all() or show_tags(Mood, episode.show)]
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
    def from_model(broadcast: Broadcast) -> "BroadcastType":
        return BroadcastType(
            id=broadcast.id,
            start_timestamp=broadcast.start_timestamp,
            end_timestamp=broadcast.end_timestamp,
            episode=EpisodeType.from_model(broadcast.episode),
            channel=ChannelType.from_model(broadcast.channel)
        )


@strawberry.type
class Query:
    @strawberry.field
    def broadcasts(self, date: str | None = None, since: str | None = None) -> list[BroadcastType]:
        queryset = Broadcast.objects.select_related("episode", "episode__show", "channel")
        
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
                
        return [BroadcastType.from_model(b) for b in queryset.all()]

    @strawberry.field
    def broadcast(self, broadcast_id: int) -> BroadcastType | None:
        try:
            broadcast = Broadcast.objects.select_related("episode", "episode__show", "channel").get(id=broadcast_id)
            return BroadcastType.from_model(broadcast)
        except Broadcast.DoesNotExist:
            return None

    @strawberry.field
    def episodes(self) -> list[EpisodeType]:
        return [EpisodeType.from_model(e) for e in Episode.objects.select_related("show").prefetch_related("show__hosts", "show__tags").all()]

    @strawberry.field
    def episode(self, episode_id: int) -> EpisodeType | None:
        try:
            episode = Episode.objects.select_related("show").prefetch_related("show__hosts", "show__tags").get(id=episode_id)
            return EpisodeType.from_model(episode)
        except Episode.DoesNotExist:
            return None

    @strawberry.field
    def shows(self) -> list[ShowType]:
        return [ShowType.from_model(s) for s in Show.objects.prefetch_related("hosts", "tags").all()]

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
