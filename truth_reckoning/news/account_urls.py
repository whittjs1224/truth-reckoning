"""URL patterns for accounts: /accounts/...

The password reset uses Django's built-in views, which make a signed,
single-use link that expires after PASSWORD_RESET_TIMEOUT (30 minutes).
The link itself (/reset/<uid>/<token>/) is in truth_reckoning/urls.py,
at a short address so it fits on one line of a plain-text email.
"""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import account_views
from .forms import ResetRequestForm

app_name = "accounts"

urlpatterns = [
    path("register/", account_views.register, name="register"),
    path("login/", account_views.login_view, name="login"),
    path("logout/", account_views.logout_view, name="logout"),
    path("forgot-password/", auth_views.PasswordResetView.as_view(
        form_class=ResetRequestForm,
        template_name="accounts/forgot_password.html",
        email_template_name="accounts/emails/password_reset.txt",
        subject_template_name="accounts/emails/password_reset_subject.txt",
        success_url=reverse_lazy("accounts:reset_sent"),
    ), name="forgot_password"),
    path("forgot-password/sent/", auth_views.PasswordResetDoneView.as_view(
        template_name="accounts/reset_sent.html",
    ), name="reset_sent"),
    path("reset/done/", auth_views.PasswordResetCompleteView.as_view(
        template_name="accounts/reset_complete.html",
    ), name="reset_complete"),
]
