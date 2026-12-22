"""Publication management pages, for editors.

Editors create publications (becoming their first editor), and the
editors of a publication change its details, choose its editors and
journalists, and can delete it while it has no articles.

Each view checks three things (Planning/access_control_and_security.md)::

    1. logged in       -> @needs (login_required)
    2. the right role  -> @needs(<permission>) -> 403 (only Editors have
                          the publisher permissions; migration 0003)
    3. scope           -> publishers_editable_by() -> 404 for a
                          publication the editor doesn't edit
"""

from django.contrib import messages
from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render

from .forms import PublisherForm
from .permissions import needs, publishers_editable_by


@needs("add_publisher")
def publisher_create(request):
    """Create a publication. The editor creating it is always one of its
    editors, so they can manage it straight away."""
    form = PublisherForm(request.POST or None,
                         initial={"editors": [request.user]})
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            publisher = form.save()
            publisher.editors.add(request.user)
        messages.success(request, f"“{publisher}” has been created.")
        return redirect(publisher)
    return render(request, "news/publisher_form.html",
                  {"form": form, "creating": True})


@needs("change_publisher")
def publisher_update(request, pk):
    """Edit a publication's details and staff (its editors only)."""
    publisher = get_object_or_404(publishers_editable_by(request.user),
                                  pk=pk)
    form = PublisherForm(request.POST or None, instance=publisher)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"“{publisher}” has been updated.")
        if request.user not in publisher.editors.all():
            messages.info(request, "You are no longer one of its editors.")
        return redirect(publisher)
    return render(request, "news/publisher_form.html",
                  {"form": form, "publisher": publisher, "creating": False})


@needs("delete_publisher")
def publisher_delete(request, pk):
    """Delete a publication (its editors only). Refused while it still has
    articles, which would otherwise lose their publication."""
    publisher = get_object_or_404(publishers_editable_by(request.user),
                                  pk=pk)
    article_count = publisher.articles.count()
    if request.method == "POST" and article_count:
        messages.error(request, "This publication still has articles, so "
                                "it can't be deleted.")
        return redirect(publisher)
    if request.method == "POST":
        try:
            name = str(publisher)
            publisher.delete()
        except ProtectedError:
            # Articles were added after the page was opened
            messages.error(request, "This publication still has articles, "
                                    "so it can't be deleted.")
            return redirect(publisher)
        messages.success(request, f"“{name}” has been deleted.")
        return redirect("news:publisher_list")
    return render(request, "news/publisher_delete.html", {
        "publisher": publisher, "article_count": article_count,
    })
