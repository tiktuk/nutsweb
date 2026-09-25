from django.conf import settings
from django.contrib import admin
from django.urls import path, include
from django.views.decorators.csrf import csrf_exempt
from nuts.api import api
from nuts.graphql import schema
from strawberry.django.views import GraphQLView

urlpatterns = [
    path("api/v1.0/", api.urls),
    path("graphql/", csrf_exempt(GraphQLView.as_view(schema=schema))),
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path("", include("pages.urls")),
]

if settings.DEBUG:
    import debug_toolbar

    urlpatterns = [
        path("__debug__/", include(debug_toolbar.urls)),
    ] + urlpatterns
