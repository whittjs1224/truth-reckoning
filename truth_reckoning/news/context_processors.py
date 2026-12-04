"""Values the navigation bar needs on every page."""

from .models import Article


def navigation(request):
    """Give templates `review_count`: an editor's articles waiting for
    review (0 for everyone else)."""
    user = request.user
    count = 0
    if user.is_authenticated and user.is_editor:
        count = Article.objects.for_review(user).count()
    return {"review_count": count}
