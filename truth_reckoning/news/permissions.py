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
    """Decorator for website views: the user must be logged in (else they
    are sent to the login page) AND have the permission (else 403).

    :param codename: The permission's codename, e.g. ``"add_article"``
        (checked as ``news.add_article``)
    :type codename: str
    :returns: A decorator to put on a view function
    :rtype: function
    """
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

    :param user: Any user, including an anonymous visitor
    :type user: :class:`news.models.User` or AnonymousUser
    :returns: The articles the user may change
    :rtype: QuerySet of :class:`news.models.Article`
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

    :param user: Any user, including an anonymous visitor
    :type user: :class:`news.models.User` or AnonymousUser
    :returns: The newsletters the user may change
    :rtype: QuerySet of :class:`news.models.Newsletter`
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
    publications (the ones they are an editor of). Everyone else: none.

    :param user: Any user, including an anonymous visitor
    :type user: :class:`news.models.User` or AnonymousUser
    :returns: The publications the user may manage
    :rtype: QuerySet of :class:`news.models.Publisher`
    """
    if not user.is_authenticated or not user.is_editor:
        return Publisher.objects.none()
    return Publisher.objects.filter(editors=user)


def can_edit_article(user, article):
    """Check whether a user may edit or delete an article.

    :param user: Any user, including an anonymous visitor
    :type user: :class:`news.models.User` or AnonymousUser
    :param article: The article
    :type article: :class:`news.models.Article`
    :returns: True if the user may change the article
    :rtype: bool
    """
    return articles_editable_by(user).filter(pk=article.pk).exists()
