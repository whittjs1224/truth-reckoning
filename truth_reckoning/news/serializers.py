"""Serializers for the REST API (Planning/api_design.md, section 5).

Fields the server controls (authors, approval fields, timestamps) are
read-only: they appear in responses and are ignored if a client sends
them.
"""

from rest_framework import serializers

from .models import ApprovalLog, Article, Newsletter, Publisher, User


def _ids(queryset):
    """A list of primary keys, or None when the data doesn't apply to the
    user's role (the "None" rule, Planning/requirements.md section 6)."""
    if queryset is None:
        return None
    return list(queryset.order_by("pk").values_list("pk", flat=True))


class UserSummarySerializer(serializers.ModelSerializer):
    """A user as shown inside other objects: id and username only.
    Email addresses are never exposed."""

    class Meta:
        model = User
        fields = ["id", "username"]
        read_only_fields = fields


class ArticleSerializer(serializers.ModelSerializer):
    """An article (api_design.md 5.1)."""

    author = UserSummarySerializer(read_only=True)
    publisher = serializers.PrimaryKeyRelatedField(
        queryset=Publisher.objects.all(), allow_null=True, required=False,
    )
    publisher_name = serializers.SerializerMethodField()
    approved_by = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = ["id", "title", "content", "author", "publisher",
                  "publisher_name", "approved", "approved_at",
                  "approved_by", "created_at", "updated_at"]
        read_only_fields = ["approved", "approved_at", "created_at",
                            "updated_at"]

    def get_publisher_name(self, article):
        """The publication's name, or None for an independent article."""
        return article.publisher.name if article.publisher else None

    def get_approved_by(self, article):
        """The approving editor's username, or None."""
        return article.approved_by.username if article.approved_by else None

    def validate(self, attrs):
        """The author must write for the chosen publication.

        On create the author is the caller; on update it's the article's
        existing author (editors don't become the author by editing).
        """
        if self.instance is not None:
            author = self.instance.author
            publisher = attrs.get("publisher", self.instance.publisher)
        else:
            author = self.context["request"].user
            publisher = attrs.get("publisher")
        if (publisher is not None and not
                publisher.journalists.filter(pk=author.pk).exists()):
            raise serializers.ValidationError({
                "publisher": "Choose a publication the author writes for, "
                             "or null for an independent article."
            })
        return attrs


class NewsletterSerializer(serializers.ModelSerializer):
    """A newsletter and its article IDs (api_design.md 5.3)."""

    author = UserSummarySerializer(read_only=True)
    articles = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Article.objects.all(), required=False,
    )

    class Meta:
        model = Newsletter
        fields = ["id", "title", "description", "author", "articles",
                  "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    def validate_articles(self, articles):
        """Newsletters may only contain approved articles."""
        unapproved = [str(article.pk) for article in articles
                      if not article.approved]
        if unapproved:
            raise serializers.ValidationError(
                "Only approved articles can go in a newsletter. Not "
                f"approved: {', '.join(unapproved)}."
            )
        return articles


class PublisherSerializer(serializers.ModelSerializer):
    """A publication with its staff (api_design.md 5.4). Read-only in
    the API: editors manage publications on the website."""

    editors = UserSummarySerializer(many=True, read_only=True)
    journalists = UserSummarySerializer(many=True, read_only=True)
    article_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Publisher
        fields = ["id", "name", "description", "website", "editors",
                  "journalists", "article_count"]
        read_only_fields = fields


class UserSerializer(serializers.ModelSerializer):
    """The caller's own profile (api_design.md 5.2).

    Fields that don't apply to the user's role are null, never an empty
    list, so a client can tell "doesn't apply" from "none yet".
    """

    subscribed_publishers = serializers.SerializerMethodField()
    subscribed_journalists = serializers.SerializerMethodField()
    articles = serializers.SerializerMethodField()
    newsletters = serializers.SerializerMethodField()
    publications = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "role", "subscribed_publishers",
                  "subscribed_journalists", "articles", "newsletters",
                  "publications"]
        read_only_fields = fields

    def get_subscribed_publishers(self, user):
        """Readers: subscribed publication IDs. Others: None."""
        return _ids(user.get_subscribed_publishers())

    def get_subscribed_journalists(self, user):
        """Readers: subscribed journalist IDs. Others: None."""
        return _ids(user.get_subscribed_journalists())

    def get_articles(self, user):
        """Journalists: IDs of their independent articles (no
        publication). Others: None."""
        return _ids(user.get_independent_articles())

    def get_newsletters(self, user):
        """Journalists: newsletter IDs. Others: None."""
        return _ids(user.get_newsletters())

    def get_publications(self, user):
        """Journalists and editors: the publications they work for.
        Readers: None."""
        if user.is_journalist:
            return _ids(user.publications.all())
        if user.is_editor:
            return _ids(user.edited_publications.all())
        return None


class ApprovalLogSerializer(serializers.ModelSerializer):
    """An entry in the approval log, written by POST /api/approved/."""

    article = serializers.PrimaryKeyRelatedField(
        queryset=Article.objects.all()
    )
    approved_by = serializers.ReadOnlyField(source="approved_by.username")

    class Meta:
        model = ApprovalLog
        fields = ["id", "article", "article_title", "approved_by",
                  "received_at"]
        read_only_fields = ["article_title", "received_at"]

    def validate_article(self, article):
        """Only approved articles can be logged."""
        if not article.approved:
            raise serializers.ValidationError(
                "This article hasn't been approved."
            )
        return article
