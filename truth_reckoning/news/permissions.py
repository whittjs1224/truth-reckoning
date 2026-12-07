"""Scope rules: WHICH articles, newsletters and publications a user may
change.

Django permissions say what kind of thing a user may do (e.g. change
articles). These functions add the third layer from
Planning/access_control_and_security.md: whose articles. The website views
and the API both use them, so the rules live in one place.
"""

from django.contrib.auth.decorators import login_required, permission_required

from .models import Article, Newsletter, Publisher


def needs(codename):
    """Decorator for website views: logged in (else the login page) AND
    has the Django permission news.<codename> (else 403)."""
    def decorator(view):
        return login_required(
            permission_required(f"news.{codename}",
                                raise_exception=True)(view)
        )
    return decorator


def articles_editable_by(user):
    """Articles a user may edit or delete.

    Journalists: their own. Editors: their publications' articles plus
    independent ones. Everyone else: none.
    """
    if not user.is_authenticated:
        return Article.objects.none()
    if user.is_journalist:
        return Article.objects.filter(author=user)
    if user.is_editor:
        return Article.objects.in_editor_scope(user)
    return Article.objects.none()


def newsletters_editable_by(user):
    """Newsletters a user may edit or delete.

    Journalists: their own. Editors: any (FR-29). Everyone else: none.
    """
    if not user.is_authenticated:
        return Newsletter.objects.none()
    if user.is_journalist:
        return Newsletter.objects.filter(author=user)
    if user.is_editor:
        return Newsletter.objects.all()
    return Newsletter.objects.none()


def publishers_editable_by(user):
    """Publications a user may edit, staff or delete: an editor's own
    publications (the ones they are an editor of). Everyone else: none."""
    if not user.is_authenticated or not user.is_editor:
        return Publisher.objects.none()
    return Publisher.objects.filter(editors=user)


def can_edit_article(user, article):
    """True if the user may edit or delete this article."""
    return articles_editable_by(user).filter(pk=article.pk).exists()
