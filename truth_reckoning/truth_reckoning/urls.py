"""Top-level URL configuration for Truth Reckoning.

/admin/      Django's admin site
/accounts/   register, log in, log out, forgotten password
/reset/...   the emailed password-reset link (kept short on purpose)
/api/        the REST API (Planning/api_design.md)
everything else goes to the news app
"""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path, reverse_lazy

from news.forms import NewPasswordForm

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("news.account_urls")),
    path("api/", include("news.api_urls")),
    path("reset/<uidb64>/<token>/",
         auth_views.PasswordResetConfirmView.as_view(
             form_class=NewPasswordForm,
             template_name="accounts/reset_password.html",
             success_url=reverse_lazy("accounts:reset_complete"),
         ), name="password_reset_confirm"),
    path("", include("news.urls")),
]
