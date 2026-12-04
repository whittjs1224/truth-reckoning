"""Shared helpers for the Truth Reckoning tests."""

from news.models import Article, Publisher, User

PASSWORD = "Str0ng-Passw0rd!"


def make_user(username, role):
    """Create a user with a role (saving puts them in the role's group)."""
    return User.objects.create_user(
        username=username, email=f"{username}@example.com",
        password=PASSWORD, role=role,
    )


def make_reader(username="reader"):
    """Create a reader."""
    return make_user(username, User.Role.READER)


def make_journalist(username="journalist"):
    """Create a journalist."""
    return make_user(username, User.Role.JOURNALIST)


def make_editor(username="editor"):
    """Create an editor."""
    return make_user(username, User.Role.EDITOR)


def make_publisher(name="Fox Valley Gazette", editors=(), journalists=()):
    """Create a publication with its editors and journalists."""
    publisher = Publisher.objects.create(name=name, description="News.")
    publisher.editors.add(*editors)
    publisher.journalists.add(*journalists)
    return publisher


def make_article(author, publisher=None, title="Council approves plan",
                 approved=False):
    """Create an article (approved=True also sets approved_at)."""
    from django.utils import timezone
    return Article.objects.create(
        author=author, publisher=publisher, title=title,
        content="The vote ends two years of debate.",
        approved=approved,
        approved_at=timezone.now() if approved else None,
    )


def make_newsletter(author, articles=(), title="Week in review"):
    """Create a newsletter containing some articles."""
    from news.models import Newsletter
    newsletter = Newsletter.objects.create(author=author, title=title,
                                           description="The week's news.")
    newsletter.articles.add(*articles)
    return newsletter
