"""App configuration for the news app."""

from django.apps import AppConfig


class NewsConfig(AppConfig):
    """Settings for the news app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "news"

    def ready(self):
        """Import the signal receivers so their @receiver decorators
        connect them when Django starts."""
        from . import signals  # noqa: F401
