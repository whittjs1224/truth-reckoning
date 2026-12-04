"""Admin site settings for the news app."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .forms import NewsUserChangeForm, NewsUserCreationForm
from .models import ApprovalLog, Article, Newsletter, Publisher, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Users, with their role and (for readers) their subscriptions."""

    form = NewsUserChangeForm
    add_form = NewsUserCreationForm
    list_display = ("username", "email", "role", "is_active", "is_staff")
    list_filter = ("role", "is_active", "is_staff")
    filter_horizontal = ("groups", "user_permissions",
                         "subscribed_publishers", "subscribed_journalists")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Role and subscriptions", {
            "fields": ("role", "subscribed_publishers",
                       "subscribed_journalists"),
            "description": "The role sets the user's group automatically. "
                           "Subscriptions are for readers only.",
        }),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("username", "email", "role", "password1",
                       "password2"),
        }),
    )

    def save_related(self, request, form, formsets, change):
        """After the form's groups are saved, re-apply the role's group,
        so editing the Groups box can't make role and group disagree."""
        super().save_related(request, form, formsets, change)
        form.instance._sync_role()


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    """Publications, with their editors and journalists."""

    list_display = ("name", "website", "created_at")
    search_fields = ("name",)
    filter_horizontal = ("editors", "journalists")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Articles, filterable by approval and publication."""

    list_display = ("title", "author", "publisher", "approved",
                    "approved_by", "created_at")
    list_filter = ("approved", "publisher")
    search_fields = ("title", "author__username")
    readonly_fields = ("approved", "approved_at", "approved_by",
                       "created_at", "updated_at")


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    """Newsletters and their articles."""

    list_display = ("title", "author", "created_at")
    search_fields = ("title", "author__username")
    filter_horizontal = ("articles",)


@admin.register(ApprovalLog)
class ApprovalLogAdmin(admin.ModelAdmin):
    """The approval log: read-only."""

    list_display = ("article_title", "approved_by", "received_at")
    readonly_fields = ("article", "article_title", "approved_by",
                       "received_at")
