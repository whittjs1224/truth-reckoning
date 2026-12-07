"""URL patterns for the news pages."""

from django.urls import path

from . import editor_views, journalist_views, publisher_views, views

app_name = "news"

urlpatterns = [
    # Reading (everyone)
    path("", views.home, name="home"),
    path("articles/<int:pk>/", views.article_detail, name="article_detail"),
    path("publishers/", views.publisher_list, name="publisher_list"),
    path("publishers/<int:pk>/", views.publisher_detail,
         name="publisher_detail"),
    path("journalists/<int:pk>/", views.journalist_detail,
         name="journalist_detail"),
    path("newsletters/", views.newsletter_list, name="newsletter_list"),
    path("newsletters/<int:pk>/", views.newsletter_detail,
         name="newsletter_detail"),

    # Journalists (and editors, for editing and deleting)
    path("dashboard/", journalist_views.dashboard, name="dashboard"),
    path("articles/new/", journalist_views.article_create,
         name="article_create"),
    path("articles/<int:pk>/edit/", journalist_views.article_update,
         name="article_update"),
    path("articles/<int:pk>/delete/", journalist_views.article_delete,
         name="article_delete"),
    path("newsletters/new/", journalist_views.newsletter_create,
         name="newsletter_create"),
    path("newsletters/<int:pk>/edit/", journalist_views.newsletter_update,
         name="newsletter_update"),
    path("newsletters/<int:pk>/delete/", journalist_views.newsletter_delete,
         name="newsletter_delete"),
    path("newsletters/<int:pk>/send/", journalist_views.newsletter_send,
         name="newsletter_send"),

    # Editors
    path("review/", editor_views.review_queue, name="review_queue"),
    path("review/<int:pk>/", editor_views.review, name="review"),
    path("review/<int:pk>/approve/", editor_views.approve, name="approve"),
    path("approvals/", editor_views.approval_log, name="approval_log"),

    # Editors: publications and their staff
    path("publishers/new/", publisher_views.publisher_create,
         name="publisher_create"),
    path("publishers/<int:pk>/edit/", publisher_views.publisher_update,
         name="publisher_update"),
    path("publishers/<int:pk>/delete/", publisher_views.publisher_delete,
         name="publisher_delete"),

    # Readers
    path("feed/", views.feed, name="feed"),
    path("subscriptions/", views.subscriptions, name="subscriptions"),
    path("publishers/<int:pk>/subscribe/", views.toggle_publisher,
         name="toggle_publisher"),
    path("journalists/<int:pk>/subscribe/", views.toggle_journalist,
         name="toggle_journalist"),
]
