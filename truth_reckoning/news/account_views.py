"""Account views: register, log in and log out.

Password reset uses Django's built-in views (see account_urls.py).
"""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LoginForm, RegisterForm


def _safe_next(request):
    """Return the ?next= address if it points to this site, else None."""
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return target
    return None


def home_for(user):
    """Where each role lands after logging in."""
    if user.is_journalist:
        return "news:dashboard"
    if user.is_editor:
        return "news:review_queue"
    return "news:home"


def register(request):
    """Create a reader or journalist account, then log the user in.

    Saving the user puts them in their role's group automatically.
    """
    if request.user.is_authenticated:
        return redirect("news:home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Welcome to Truth Reckoning, {user}!")
        return redirect(_safe_next(request) or home_for(user))
    return render(request, "accounts/register.html",
                  {"form": form, "next": _safe_next(request)})


def login_view(request):
    """Log a user in."""
    if request.user.is_authenticated:
        return redirect("news:home")
    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        messages.success(request, f"Welcome back, {user}.")
        return redirect(_safe_next(request) or home_for(user))
    return render(request, "accounts/login.html",
                  {"form": form, "next": _safe_next(request)})


@require_POST
def logout_view(request):
    """Log out (POST only)."""
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("news:home")
