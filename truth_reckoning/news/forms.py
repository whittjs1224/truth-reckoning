"""Forms for the news app."""

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordResetForm,
    SetPasswordForm,
    UserChangeForm,
    UserCreationForm,
)

from django.db.models import Q

from .models import Article, Newsletter, Publisher, User


class BootstrapMixin:
    """Add Bootstrap's CSS classes to every field's widget."""

    def __init__(self, *args, **kwargs):
        """Set the right Bootstrap class for each kind of input."""
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.RadioSelect,
                                   forms.CheckboxSelectMultiple)):
                css = "form-check-input"
            elif isinstance(widget, forms.Select):
                css = "form-select"
            else:
                css = "form-control"
            widget.attrs["class"] = css


# ------------------------------------------------------------- accounts
class RegisterForm(BootstrapMixin, UserCreationForm):
    """Sign-up form for all three roles. Saving the user puts them in
    their role's group, which gives them that role's permissions."""

    ROLE_CHOICES = [
        (User.Role.READER, "Reader: follow publications and journalists"),
        (User.Role.JOURNALIST, "Journalist: write articles and "
                               "newsletters"),
        (User.Role.EDITOR, "Editor: run publications and review and "
                           "approve articles"),
    ]

    role = forms.ChoiceField(label="I am a…", choices=ROLE_CHOICES,
                             widget=forms.RadioSelect,
                             initial=User.Role.READER)
    email = forms.EmailField(
        help_text="Used for article alerts and password resets."
    )
    field_order = ["role", "username", "email", "password1", "password2"]

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["role", "username", "email"]

    def clean_email(self):
        """Email addresses are unique, ignoring capital letters."""
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with that email already exists."
            )
        return email


class LoginForm(BootstrapMixin, AuthenticationForm):
    """Django's login form, styled, with a general error message."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Invalid username or password.",
    }


class ResetRequestForm(BootstrapMixin, PasswordResetForm):
    """Django's "forgot password" form, styled."""


class NewPasswordForm(BootstrapMixin, SetPasswordForm):
    """Django's "set a new password" form, styled."""


# ------------------------------------------------- articles, newsletters
class ArticleForm(BootstrapMixin, forms.ModelForm):
    """Write or edit an article. The author is set by the view; the
    publication list offers only the author's own publications."""

    class Meta:
        model = Article
        fields = ["title", "publisher", "content"]
        labels = {"content": "Article text", "publisher": "Publication"}
        widgets = {"content": forms.Textarea(attrs={"rows": 14})}

    def __init__(self, *args, **kwargs):
        """Limit the publication choices to the author's publications.

        The article's current publication is kept in the list even if
        the author has since been removed from it, so it is never changed
        silently; the model's clean() then asks for another choice.
        """
        super().__init__(*args, **kwargs)
        author = self.instance.author
        field = self.fields["publisher"]
        field.queryset = Publisher.objects.filter(
            Q(journalists=author) | Q(pk=self.instance.publisher_id)
        ).distinct()
        field.empty_label = "Independent (no publication)"
        field.help_text = "Only publications the author writes for are listed."


class NewsletterForm(BootstrapMixin, forms.ModelForm):
    """Create or edit a newsletter from approved articles."""

    articles = forms.ModelMultipleChoiceField(
        queryset=Article.objects.approved().select_related("author"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        help_text="Only published (approved) articles can be included.",
    )

    class Meta:
        model = Newsletter
        fields = ["title", "description", "articles"]
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}


# ------------------------------------------------------------ publications
class PublisherForm(BootstrapMixin, forms.ModelForm):
    """Create or edit a publication and choose its staff (editors only).

    Only users with the Editor role can be chosen as editors, and only
    journalists as journalists.
    """

    editors = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role=User.Role.EDITOR,
                                     is_active=True).order_by("username"),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Choose at least one editor."},
        help_text="Editors review and approve this publication's articles "
                  "and can change its details and staff. Keep at least "
                  "one.",
    )
    journalists = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role=User.Role.JOURNALIST,
                                     is_active=True).order_by("username"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        help_text="Journalists can write articles for this publication. "
                  "Removing one keeps the articles they already wrote.",
    )

    class Meta:
        model = Publisher
        fields = ["name", "description", "website", "editors",
                  "journalists"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def clean_name(self):
        """Names are unique, ignoring capital letters."""
        name = self.cleaned_data["name"].strip()
        clash = Publisher.objects.filter(name__iexact=name)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError(
                "A publication with that name already exists."
            )
        return name


# ------------------------------------------------------------ admin site
class NewsUserCreationForm(UserCreationForm):
    """Django's user-creation form, for the custom user model (admin)."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "email", "role"]


class NewsUserChangeForm(UserChangeForm):
    """Django's user-change form, for the custom user model (admin)."""

    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"

    def clean(self):
        """Only readers may have subscriptions."""
        cleaned = super().clean()
        role = cleaned.get("role")
        if role and role != User.Role.READER and (
                cleaned.get("subscribed_publishers")
                or cleaned.get("subscribed_journalists")):
            self.add_error(None, "Only readers can have subscriptions. "
                                 "Remove them, or set the role to Reader.")
        return cleaned
