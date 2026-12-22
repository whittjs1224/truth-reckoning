"""Permission classes for the REST API.

Together with IsAuthenticated (the default for every endpoint) they give
the API the same three layers as the website
(Planning/access_control_and_security.md):

1. Logged in .................. IsAuthenticated          -> 401
2. The right role ............. RoleRules, IsReader, ... -> 403
3. The right article/newsletter ArticleScope, ...        -> 403

The role layer checks both the user's role and the Django permission
their group grants (migration 0002_create_groups), so a superuser
without a newsroom role can't write articles either.
"""

from typing import NamedTuple

from rest_framework.permissions import BasePermission

from .models import Article
from .permissions import can_edit_article, newsletters_editable_by


class Rule(NamedTuple):
    """Who may perform one viewset action."""

    roles: tuple            # e.g. ("journalist",)
    permission: str         # e.g. "news.add_article"
    message: str            # the 403 message


class RoleRules(BasePermission):
    """The role layer for viewsets.

    A viewset lists its rules per action, for example::

        role_rules = {"create": Rule(("journalist",), "news.add_article",
                                     "Only journalists can create articles.")}

    Actions without a rule (list, retrieve) are open to any logged-in user.

    :ivar message: The 403 message; set to the failing rule's message
    """

    message = "Your role can't do this."

    def has_permission(self, request, view):
        """True if the action has no rule, or the user meets it."""
        rule = getattr(view, "role_rules", {}).get(view.action)
        if rule is None:
            return True
        user = request.user
        allowed = (user.is_authenticated and user.role in rule.roles
                   and user.has_perm(rule.permission))
        if not allowed:
            self.message = rule.message
        return allowed


class IsReader(BasePermission):
    """Readers only."""

    message = "Only readers have subscriptions."

    def has_permission(self, request, view):
        """True if the user's role is Reader."""
        return request.user.is_authenticated and request.user.is_reader


class IsEditor(BasePermission):
    """Editors only."""

    message = "Only editors can use this endpoint."

    def has_permission(self, request, view):
        """True if the user's role is Editor."""
        return request.user.is_authenticated and request.user.is_editor


class ArticleScope(BasePermission):
    """The scope layer for articles: which article, not just which kind of
    action.

    Changing or deleting: the article's journalist, or an editor of its
    publication (independent articles: any editor).
    Approving: an editor whose scope includes the article.
    Reading is decided by the queryset, so it always passes here.
    """

    message = ("You can only change your own articles, or, as an editor, "
               "articles in your publications.")

    def has_object_permission(self, request, view, obj):
        """True if the user may perform this action on this article."""
        if view.action in ("update", "partial_update", "destroy"):
            return can_edit_article(request.user, obj)
        if view.action == "approve":
            self.message = ("You can only approve articles in your "
                            "publications, or independent articles.")
            return (Article.objects.in_editor_scope(request.user)
                    .filter(pk=obj.pk).exists())
        return True


class NewsletterScope(BasePermission):
    """The scope layer for newsletters: journalists change their own;
    editors may change any."""

    message = "You can only change your own newsletters."

    def has_object_permission(self, request, view, obj):
        """True if the user may change or delete this newsletter."""
        if view.action in ("update", "partial_update", "destroy"):
            return (newsletters_editable_by(request.user)
                    .filter(pk=obj.pk).exists())
        return True
