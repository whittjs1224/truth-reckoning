"""REST API views (Planning/api_design.md, section 4).

Every endpoint needs a valid token (or a website login) by default;
see REST_FRAMEWORK in settings.py. Who may do what is set by the
permission classes in api_permissions.py.
"""

from django.db.models import Count, Q
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .api_permissions import (ArticleScope, IsEditor, IsReader,
                              NewsletterScope, Rule, RoleRules)
from .models import AlreadyApproved, ApprovalLog, Article, Newsletter
from .models import Publisher
from .serializers import (ApprovalLogSerializer, ArticleSerializer,
                          NewsletterSerializer, PublisherSerializer,
                          UserSerializer)

JOURNALIST = ("journalist",)
JOURNALIST_OR_EDITOR = ("journalist", "editor")
EDITOR = ("editor",)
WRITE_ACTIONS = ("update", "partial_update", "destroy", "approve")


def _id_filter(request, name):
    """Read an optional ID from the query string (e.g. ?publisher=2).

    Returns None if it's absent; raises a 400 if it isn't a number.
    """
    value = request.query_params.get(name)
    if value in (None, ""):
        return None
    if not value.isdigit():
        raise ValidationError({name: "Must be a whole-number ID."})
    return int(value)


class ArticleViewSet(viewsets.ModelViewSet):
    """Articles: the endpoints under ``/api/articles/``.

    ::

        GET    /api/articles/               approved articles (any role);
                                            ?publisher=ID, ?journalist=ID
        GET    /api/articles/subscribed/    a reader's subscribed articles
        GET    /api/articles/{id}/          one article the caller may see
        POST   /api/articles/               create (journalists)
        PUT    /api/articles/{id}/          update (own journalist or
        PATCH                               editor in scope)
        DELETE /api/articles/{id}/          delete (same)
        POST   /api/articles/{id}/approve/  approve (editors in scope)
    """

    serializer_class = ArticleSerializer
    permission_classes = [IsAuthenticated, RoleRules, ArticleScope]
    lookup_value_regex = r"\d+"
    role_rules = {
        "create": Rule(JOURNALIST, "news.add_article",
                       "Only journalists can create articles."),
        "update": Rule(JOURNALIST_OR_EDITOR, "news.change_article",
                       "Only journalists and editors can change "
                       "articles."),
        "partial_update": Rule(JOURNALIST_OR_EDITOR, "news.change_article",
                               "Only journalists and editors can change "
                               "articles."),
        "destroy": Rule(JOURNALIST_OR_EDITOR, "news.delete_article",
                        "Only journalists and editors can delete "
                        "articles."),
        "approve": Rule(EDITOR, "news.approve_article",
                        "Only editors can approve articles."),
    }

    def get_queryset(self):
        """Which articles each action works on.

        Lists show approved articles only. Reading one article also allows
        the caller's own drafts (journalists) or in-scope drafts
        (editors); anything else is a 404. Changing actions look at every
        article, so an out-of-scope one gets a clear 403 from ArticleScope
        rather than a 404.
        """
        articles = Article.objects.select_related(
            "author", "publisher", "approved_by"
        )
        if self.action in WRITE_ACTIONS:
            return articles
        if self.action == "retrieve":
            return articles.visible_to(self.request.user)
        articles = articles.approved()
        publisher = _id_filter(self.request, "publisher")
        journalist = _id_filter(self.request, "journalist")
        if publisher is not None:
            articles = articles.filter(publisher_id=publisher)
        if journalist is not None:
            articles = articles.filter(author_id=journalist)
        return articles

    def perform_create(self, serializer):
        """The caller is the author; new articles always start
        unapproved."""
        serializer.save(author=self.request.user, approved=False,
                        approved_at=None, approved_by=None)

    def perform_update(self, serializer):
        """A journalist's edit of an approved article sends it back for
        review (as on the website). An editor's edit keeps the approval."""
        article = serializer.instance
        if article.approved and self.request.user == article.author:
            serializer.save(approved=False, approved_at=None,
                            approved_by=None)
        else:
            serializer.save()

    @action(detail=False, permission_classes=[IsAuthenticated, IsReader])
    def subscribed(self, request):
        """GET /api/articles/subscribed/ - approved articles from the
        reader's subscribed publications or journalists."""
        articles = (Article.objects.subscribed_for(request.user)
                    .select_related("author", "publisher", "approved_by"))
        page = self.paginate_queryset(articles)
        if page is None:                       # pagination switched off
            return Response(self.get_serializer(articles, many=True).data)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """POST /api/articles/{id}/approve/ - approve the article.

        Uses the same Article.approve() as the website, so the
        article_approved signal emails subscribers and logs the approval
        at /api/approved/. 409 if it's already approved.
        """
        article = self.get_object()
        try:
            results = article.approve(request.user)
        except AlreadyApproved as error:
            return Response({"detail": str(error)},
                            status=status.HTTP_409_CONFLICT)
        return Response({
            "detail": "Article approved.",
            "article": self.get_serializer(article).data,
            # What the signal's receivers reported (filled in once the
            # approval is committed: straight away in normal use)
            "notifications": results,
        })


class NewsletterViewSet(viewsets.ModelViewSet):
    """Newsletters.

    GET                /api/newsletters/, /api/newsletters/{id}/  any role
    POST               /api/newsletters/          journalists
    PUT, PATCH, DELETE /api/newsletters/{id}/     its journalist; editors
    """

    serializer_class = NewsletterSerializer
    permission_classes = [IsAuthenticated, RoleRules, NewsletterScope]
    lookup_value_regex = r"\d+"
    queryset = (Newsletter.objects.select_related("author")
                .prefetch_related("articles"))
    role_rules = {
        "create": Rule(JOURNALIST, "news.add_newsletter",
                       "Only journalists can create newsletters."),
        "update": Rule(JOURNALIST_OR_EDITOR, "news.change_newsletter",
                       "Only journalists and editors can change "
                       "newsletters."),
        "partial_update": Rule(JOURNALIST_OR_EDITOR,
                               "news.change_newsletter",
                               "Only journalists and editors can change "
                               "newsletters."),
        "destroy": Rule(JOURNALIST_OR_EDITOR, "news.delete_newsletter",
                        "Only journalists and editors can delete "
                        "newsletters."),
    }

    def perform_create(self, serializer):
        """The caller is the newsletter's author."""
        serializer.save(author=self.request.user)


class PublisherViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/publishers/ and /api/publishers/{id}/ - publications with
    their editors, journalists and number of approved articles."""

    serializer_class = PublisherSerializer
    lookup_value_regex = r"\d+"
    queryset = (Publisher.objects
                .annotate(article_count=Count(
                    "articles", filter=Q(articles__approved=True),
                    distinct=True))
                .prefetch_related("editors", "journalists"))


class CurrentUser(APIView):
    """GET /api/users/me/ - the caller's own profile. Fields that don't
    apply to their role are null."""

    def get(self, request):
        """Return the caller's profile."""
        return Response(UserSerializer(request.user).data)


class ApprovalLogListCreate(generics.ListCreateAPIView):
    """POST /api/approved/ - log an approved article (used by the
    article_approved signal). GET /api/approved/ - list the log.
    Editors only."""

    serializer_class = ApprovalLogSerializer
    permission_classes = [IsAuthenticated, IsEditor]
    queryset = ApprovalLog.objects.select_related("approved_by")

    def perform_create(self, serializer):
        """Record who approved it and copy the title at this moment."""
        article = serializer.validated_data["article"]
        serializer.save(approved_by=self.request.user,
                        article_title=article.title)
