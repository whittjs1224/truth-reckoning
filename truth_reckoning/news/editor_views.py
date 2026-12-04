"""Editor pages: the review queue, reviewing and approving articles, and
the approval log.

Approving needs the custom news.approve_article permission (Editors
group only) AND the article to be in the editor's scope.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .emails import readers_for_article
from .models import AlreadyApproved, ApprovalLog, Article


def editor_only(view):
    """Decorator: logged in AND has news.approve_article, else 403."""
    return login_required(
        permission_required("news.approve_article",
                            raise_exception=True)(view)
    )


@editor_only
def review_queue(request):
    """Unapproved articles in this editor's scope, oldest first."""
    articles = (Article.objects.for_review(request.user)
                .select_related("author", "publisher"))
    return render(request, "news/review_queue.html", {"articles": articles})


@editor_only
def review(request, pk):
    """Read an article before approving, editing or deleting it."""
    article = get_object_or_404(
        Article.objects.in_editor_scope(request.user)
        .select_related("author", "publisher"),
        pk=pk,
    )
    if article.approved:
        messages.info(request, "This article has already been approved.")
        return redirect(article)
    return render(request, "news/review.html", {
        "article": article,
        "subscriber_count": readers_for_article(article).count(),
    })


@require_POST
@editor_only
def approve(request, pk):
    """Approve an article (POST only). The approval fires the
    article_approved signal: subscriber emails and the /api/approved/
    log."""
    article = get_object_or_404(
        Article.objects.in_editor_scope(request.user), pk=pk
    )
    try:
        results = article.approve(request.user)
    except AlreadyApproved as error:
        messages.info(request, str(error))
        return redirect(article)
    _report(request, article, results)
    return redirect("news:review_queue")


def _report(request, article, results):
    """Tell the editor what the approval's receivers managed to do."""
    messages.success(request, f"Approved: “{article}” is now published.")
    emailed = results.get("email_subscribers")
    if emailed is None and "email_subscribers" in results:
        messages.warning(request, "The subscriber emails couldn't be sent. "
                                  "The error has been logged.")
    elif emailed is not None:
        messages.info(request, f"Emailed {emailed} subscriber"
                               f"{'' if emailed == 1 else 's'}.")
    if results.get("log_to_api") is False:
        messages.warning(request, "The approval couldn't be logged at "
                                  "/api/approved/. The error has been "
                                  "logged.")


@editor_only
def approval_log(request):
    """The /api/approved/ log, plus any approved articles missing from
    it (e.g. because the POST failed)."""
    entries = ApprovalLog.objects.select_related("approved_by", "article")
    missing = (Article.objects.approved()
               .filter(approval_logs__isnull=True)
               .select_related("approved_by"))
    return render(request, "news/approval_log.html",
                  {"entries": entries, "missing": missing})
