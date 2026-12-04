"""URL patterns for the REST API: /api/...

The router builds the article, newsletter and publisher URLs, including
/api/articles/subscribed/ and /api/articles/{id}/approve/ from the
viewsets' @action methods. /api/ itself lists the endpoints in a browser.
"""

from django.urls import path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from . import api_views

app_name = "api"

router = DefaultRouter()
router.register("articles", api_views.ArticleViewSet, basename="article")
router.register("newsletters", api_views.NewsletterViewSet,
                basename="newsletter")
router.register("publishers", api_views.PublisherViewSet,
                basename="publisher")

urlpatterns = [
    path("token/", obtain_auth_token, name="token"),
    path("approved/", api_views.ApprovalLogListCreate.as_view(),
         name="approved"),
    path("users/me/", api_views.CurrentUser.as_view(), name="me"),
] + router.urls
