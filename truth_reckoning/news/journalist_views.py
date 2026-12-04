"""Writing pages: the journalist dashboard, articles and newsletters.

Each view checks three things (Planning/access_control_and_security.md):
1. logged in       -> @login_required
2. the right role  -> @permission_required(..., raise_exception=True) -> 403
3. scope           -> look-ups through permissions.py -> 404
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .emails import send_newsletter
from .forms import ArticleForm, NewsletterForm
from .models import Article, Newsletter
from .permissions import articles_editable_by, newsletters_editable_by


def needs(codename):
    """Decorator: logged in AND has news.<codename>, else 403."""
    def decorator(view):
        return login_required(
            permission_required(f"news.{codename}",
                                raise_exception=True)(view)
        )
    return decorator


def _after_save(user, article=None):
    """Journalists go back to their dashboard; editors to the article
    (or, after a delete, to the home page)."""
    if not user.is_editor:
        return redirect("news:dashboard")
    if article is not None:
        return redirect(article)
    return redirect("news:home")


# --------------------------------------------------------------- dashboard
@needs("add_article")          # only journalists have this permission
def dashboard(request):
    """The journalist's own articles (with status) and newsletters."""
    return render(request, "news/dashboard.html", {
        "articles": (request.user.articles.select_related("publisher")
                     .order_by("-updated_at")),
        "newsletters": request.user.newsletters.prefetch_related("articles"),
    })


# ---------------------------------------------------------------- articles
@needs("add_article")
def article_create(request):
    """Write a new article. It always starts unapproved."""
    form = ArticleForm(request.POST or None,
                       instance=Article(author=request.user))
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Article saved and sent for review. "
                                  "An editor will check it before it is "
                                  "published.")
        return redirect("news:dashboard")
    return render(request, "news/article_form.html",
                  {"form": form, "title": "New article"})


@needs("change_article")
def article_update(request, pk):
    """Edit an article in the user's scope.

    If its journalist edits an approved article, it goes back for review,
    so nothing reaches readers without an editor seeing it. Editors' edits
    keep the approval.
    """
    article = get_object_or_404(articles_editable_by(request.user), pk=pk)
    was_approved = article.approved
    form = ArticleForm(request.POST or None, instance=article)
    if request.method == "POST" and form.is_valid():
        article = form.save(commit=False)
        if was_approved and request.user == article.author:
            article.approved = False
            article.approved_at = None
            article.approved_by = None
            messages.info(request, "Your changes were saved, and the article "
                                   "has gone back to the editors for review.")
        else:
            messages.success(request, "Article saved.")
        article.save()
        return _after_save(request.user, article)
    return render(request, "news/article_form.html", {
        "form": form, "title": "Edit article", "article": article,
        "was_approved": was_approved,
    })


@needs("delete_article")
def article_delete(request, pk):
    """Confirm (GET), then delete (POST) an article in the user's scope."""
    article = get_object_or_404(articles_editable_by(request.user), pk=pk)
    if request.method == "POST":
        title = article.title
        article.delete()
        messages.success(request, f"Article “{title}” deleted.")
        return _after_save(request.user)
    return render(request, "news/confirm_delete.html", {
        "object": article, "kind": "article",
        "cancel_url": article.get_absolute_url(),
    })


# ------------------------------------------------------------- newsletters
@needs("add_newsletter")
def newsletter_create(request):
    """Create a newsletter from approved articles."""
    form = NewsletterForm(request.POST or None,
                          instance=Newsletter(author=request.user))
    if request.method == "POST" and form.is_valid():
        newsletter = form.save()
        messages.success(request, f"Newsletter “{newsletter}” created.")
        return redirect("news:dashboard")
    return render(request, "news/newsletter_form.html",
                  {"form": form, "title": "New newsletter"})


@needs("change_newsletter")
def newsletter_update(request, pk):
    """Edit a newsletter: journalists their own, editors any."""
    newsletter = get_object_or_404(newsletters_editable_by(request.user),
                                   pk=pk)
    form = NewsletterForm(request.POST or None, instance=newsletter)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Newsletter “{newsletter}” saved.")
        if request.user.is_editor:
            return redirect(newsletter)
        return redirect("news:dashboard")
    return render(request, "news/newsletter_form.html", {
        "form": form, "title": "Edit newsletter", "newsletter": newsletter,
    })


@needs("delete_newsletter")
def newsletter_delete(request, pk):
    """Confirm (GET), then delete (POST) a newsletter in the user's
    scope."""
    newsletter = get_object_or_404(newsletters_editable_by(request.user),
                                   pk=pk)
    if request.method == "POST":
        title = newsletter.title
        newsletter.delete()
        messages.success(request, f"Newsletter “{title}” deleted.")
        if request.user.is_editor:
            return redirect("news:newsletter_list")
        return redirect("news:dashboard")
    return render(request, "news/confirm_delete.html", {
        "object": newsletter, "kind": "newsletter",
        "cancel_url": newsletter.get_absolute_url(),
    })


@require_POST
@needs("add_newsletter")
def newsletter_send(request, pk):
    """Email a newsletter to the readers who follow its author.
    Only the author can send it."""
    newsletter = get_object_or_404(Newsletter, pk=pk, author=request.user)
    sent = send_newsletter(newsletter)
    if sent is None:
        messages.warning(request, "The newsletter couldn't be emailed right "
                                  "now. Please try again later.")
    elif sent == 0:
        messages.info(request, "Nobody follows you yet, so there was no one "
                               "to send it to.")
    else:
        messages.success(request, f"Newsletter emailed to {sent} "
                                  f"subscriber{'' if sent == 1 else 's'}.")
    return redirect("news:dashboard")
