"""Views for reading the news and following sources.

Public pages show approved articles only. Following, My feed and
Subscriptions are for readers.
"""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Article, Newsletter, Publisher, User
from .permissions import (can_edit_article, newsletters_editable_by,
                          publishers_editable_by)

ARTICLES_PER_PAGE = 10


# ----------------------------------------------------------------- helpers
def reader_required(view):
    """Decorator: logged in (else the login page) and a reader (else 403)."""
    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_reader:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def _page(request, queryset):
    """One page of a list, from ?page=."""
    return Paginator(queryset, ARTICLES_PER_PAGE).get_page(
        request.GET.get("page")
    )


def _back(request, fallback):
    """Return to the page a form came from, if it is on this site."""
    target = request.POST.get("next")
    if target and url_has_allowed_host_and_scheme(
            target, allowed_hosts={request.get_host()}):
        return redirect(target)
    return redirect(fallback)


def _approved_articles():
    """Approved articles with their author and publisher, in one query."""
    return Article.objects.approved().select_related("author", "publisher")


# ---------------------------------------------------------------- articles
def home(request):
    """Home page: approved articles, newest first, with a title search,
    plus publications and the latest newsletters in a side column."""
    articles = _approved_articles()
    query = request.GET.get("q", "").strip()
    if query:
        articles = articles.filter(title__icontains=query)
    return render(request, "news/article_list.html", {
        "page_obj": _page(request, articles),
        "query": query,
        "publishers": Publisher.objects.all()[:8],
        "newsletters": Newsletter.objects.select_related("author")[:5],
    })


def article_detail(request, pk):
    """One article. Unapproved articles are visible only to their author
    and the editors responsible for them; for anyone else they don't
    exist (404)."""
    article = get_object_or_404(
        Article.objects.visible_to(request.user)
        .select_related("author", "publisher"),
        pk=pk,
    )
    user = request.user
    context = {"article": article,
               "can_edit": can_edit_article(user, article)}
    if user.is_authenticated and user.is_reader:
        context["following_author"] = user.subscribed_journalists.filter(
            pk=article.author_id).exists()
        context["following_publisher"] = (
            article.publisher_id is not None
            and user.subscribed_publishers.filter(
                pk=article.publisher_id).exists()
        )
    return render(request, "news/article_detail.html", context)


# ------------------------------------------------- publishers, journalists
def publisher_list(request):
    """All publications, with how many approved articles each has."""
    publishers = Publisher.objects.annotate(
        article_count=Count("articles", filter=Q(articles__approved=True))
    )
    managed = set(publishers_editable_by(request.user)
                  .values_list("pk", flat=True))
    return render(request, "news/publisher_list.html",
                  {"publishers": publishers, "managed": managed})


def publisher_detail(request, pk):
    """A publication: description, journalists and approved articles."""
    publisher = get_object_or_404(Publisher, pk=pk)
    user = request.user
    following = (user.is_authenticated and user.is_reader
                 and user.subscribed_publishers.filter(pk=pk).exists())
    return render(request, "news/publisher_detail.html", {
        "publisher": publisher,
        "editors": publisher.editors.all(),
        "journalists": publisher.journalists.all(),
        "can_manage": publishers_editable_by(user).filter(pk=pk).exists(),
        "page_obj": _page(request,
                          _approved_articles().filter(publisher=publisher)),
        "following": following,
    })


def journalist_detail(request, pk):
    """A journalist: their publications, newsletters and approved
    articles. Users who aren't journalists don't have a page (404)."""
    journalist = get_object_or_404(User, pk=pk, role=User.Role.JOURNALIST)
    user = request.user
    following = (user.is_authenticated and user.is_reader
                 and user.subscribed_journalists.filter(pk=pk).exists())
    return render(request, "news/journalist_detail.html", {
        "journalist": journalist,
        "publications": journalist.publications.all(),
        "newsletters": journalist.newsletters.all(),
        "page_obj": _page(request,
                          _approved_articles().filter(author=journalist)),
        "following": following,
    })


# ------------------------------------------------------------ newsletters
def newsletter_list(request):
    """All newsletters, newest first."""
    newsletters = Newsletter.objects.select_related("author").annotate(
        article_count=Count("articles", filter=Q(articles__approved=True))
    )
    return render(request, "news/newsletter_list.html",
                  {"newsletters": newsletters})


def newsletter_detail(request, pk):
    """A newsletter and its approved articles."""
    newsletter = get_object_or_404(
        Newsletter.objects.select_related("author"), pk=pk
    )
    articles = newsletter.articles.approved().select_related("author",
                                                             "publisher")
    can_edit = newsletters_editable_by(request.user).filter(
        pk=newsletter.pk).exists()
    return render(request, "news/newsletter_detail.html", {
        "newsletter": newsletter, "articles": articles, "can_edit": can_edit,
    })


# ---------------------------------------------------------------- readers
@reader_required
def feed(request):
    """My feed: approved articles from the reader's subscriptions."""
    articles = (Article.objects.subscribed_for(request.user)
                .select_related("author", "publisher"))
    return render(request, "news/feed.html",
                  {"page_obj": _page(request, articles)})


@reader_required
def subscriptions(request):
    """The publications and journalists the reader follows."""
    return render(request, "news/subscriptions.html", {
        "publishers": request.user.subscribed_publishers.all(),
        "journalists": request.user.subscribed_journalists.all(),
    })


@require_POST
@reader_required
def toggle_publisher(request, pk):
    """Follow a publication, or unfollow it if already followed."""
    publisher = get_object_or_404(Publisher, pk=pk)
    followed = request.user.subscribed_publishers
    if followed.filter(pk=pk).exists():
        followed.remove(publisher)
        messages.info(request, f"You've unfollowed {publisher}.")
    else:
        followed.add(publisher)
        messages.success(request, f"You're now following {publisher}. "
                                  "We'll email you when they publish.")
    return _back(request, publisher.get_absolute_url())


@require_POST
@reader_required
def toggle_journalist(request, pk):
    """Follow a journalist, or unfollow them if already followed."""
    journalist = get_object_or_404(User, pk=pk, role=User.Role.JOURNALIST)
    followed = request.user.subscribed_journalists
    if followed.filter(pk=pk).exists():
        followed.remove(journalist)
        messages.info(request, f"You've unfollowed {journalist}.")
    else:
        followed.add(journalist)
        messages.success(request, f"You're now following {journalist}. "
                                  "We'll email you when they publish.")
    return _back(request, reverse("news:journalist_detail",
                                  args=[journalist.pk]))
