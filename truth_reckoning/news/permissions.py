"""Scope rules: WHICH articles and newsletters a user may change.

Django permissions say what kind of thing a user may do (e.g. change
articles). These functions add the third layer from
Planning/access_control_and_security.md: whose articles. The website views
and the API both use them, so the rules live in one place.
"""

from .models import Article, Newsletter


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


def can_edit_article(user, article):
    """True if the user may edit or delete this article."""
    return articles_editable_by(user).filter(pk=article.pk).exists()
