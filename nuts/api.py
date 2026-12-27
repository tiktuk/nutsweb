from datetime import datetime
from typing import Optional

from django.shortcuts import get_object_or_404
from django.utils.timezone import make_aware
from ninja import ModelSchema, NinjaAPI
from taggit.models import Tag

from .models import Broadcast, Channel, Episode, Host, Show

api = NinjaAPI(version="1.0")


# Schemas
class TagSchema(ModelSchema):
    class Meta:
        model = Tag
        fields = ["id", "name", "slug"]


class ChannelSchema(ModelSchema):
    class Meta:
        model = Channel
        fields = ["id", "name"]


class HostSchema(ModelSchema):
    tags: list[TagSchema]

    class Meta:
        model = Host
        fields = ["id", "name", "bio", "image_url", "social_links"]

    @staticmethod
    def resolve_tags(obj):
        return [{"id": tag.id, "name": tag.name, "slug": tag.slug} for tag in obj.tags.all()]


class ShowSchema(ModelSchema):
    hosts: list[HostSchema]
    tags: list[TagSchema]

    class Meta:
        model = Show
        fields = [
            "id",
            "name",
            "description",
            "show_alias",
            "external_links",
            "location_short",
            "location_long",
            "intensity",
            "brand",
        ]

    @staticmethod
    def resolve_tags(obj):
        return [{"id": tag.id, "name": tag.name, "slug": tag.slug} for tag in obj.tags.all()]


class EpisodeSchema(ModelSchema):
    show: ShowSchema

    class Meta:
        model = Episode
        fields = [
            "id",
            "broadcast_title",
            "description",
            "episode_alias",
            "status",
            "start_timestamp",
            "end_timestamp",
            "broadcast",
            "mixcloud_url",
            "location_short",
            "location_long",
            "intensity",
            "external_links",
        ]


class BroadcastSchema(ModelSchema):
    episode: EpisodeSchema
    channel: ChannelSchema

    class Meta:
        model = Broadcast
        fields = ["id", "start_timestamp", "end_timestamp"]


# Endpoints
@api.get("/broadcasts", response=list[BroadcastSchema])
def list_broadcasts(request, date: str | None = None, since: str | None = None):
    queryset = Broadcast.objects.select_related("episode", "episode__show", "channel")
    
    if date:
        try:
            filter_date = datetime.strptime(date, "%Y-%m-%d")
            filter_date = make_aware(filter_date)
            queryset = queryset.filter(
                start_timestamp__date=filter_date.date()
            )
        except ValueError:
            return []
            
    if since:
        try:
            since_date = datetime.strptime(since, "%Y-%m-%d")
            since_date = make_aware(since_date)
            queryset = queryset.filter(
                start_timestamp__gte=since_date
            )
        except ValueError:
            return []
            
    return queryset.all()


@api.get("/broadcasts/{broadcast_id}", response=BroadcastSchema)
def get_broadcast(request, broadcast_id: int):
    return get_object_or_404(
        Broadcast.objects.select_related("episode", "episode__show", "channel"),
        id=broadcast_id,
    )


@api.get("/episodes", response=list[EpisodeSchema])
def list_episodes(request):
    return Episode.objects.select_related("show").prefetch_related("show__hosts", "show__tags").all()


@api.get("/episodes/{episode_id}", response=EpisodeSchema)
def get_episode(request, episode_id: int):
    return get_object_or_404(
        Episode.objects.select_related("show").prefetch_related("show__hosts", "show__tags"),
        id=episode_id,
    )


@api.get("/shows", response=list[ShowSchema])
def list_shows(request):
    return Show.objects.prefetch_related("hosts", "tags").all()


@api.get("/shows/{show_id}", response=ShowSchema)
def get_show(request, show_id: int):
    return get_object_or_404(Show.objects.prefetch_related("hosts", "tags"), id=show_id)


@api.get("/hosts", response=list[HostSchema])
def list_hosts(request):
    return Host.objects.prefetch_related("tags").all()


@api.get("/hosts/{host_id}", response=HostSchema)
def get_host(request, host_id: int):
    return get_object_or_404(Host.objects.prefetch_related("tags"), id=host_id)
