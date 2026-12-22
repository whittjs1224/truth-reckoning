"""Database models for Truth Reckoning.

The app's data: :class:`User` (with a reader, journalist or editor role),
:class:`Publisher`, :class:`Article`, :class:`Newsletter` and
:class:`ApprovalLog`. :class:`ArticleQuerySet` holds the article queries
each role needs.

See Planning/data_model.md for the design and normalisation.
"""

from django.conf import settings
from django.contrib.auth.models import AbstractUser, Group
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone


class User(AbstractUser):
    """The custom user model: Django's user plus a role and, for readers,
    their subscriptions.

    Saving a user puts them in the group named after their role (and takes
    them out of the other role groups), so role and group always agree.
    """

    class Role(models.TextChoices):
        READER = "reader", "Reader"
        JOURNALIST = "journalist", "Journalist"
        EDITOR = "editor", "Editor"

    # Each role's group, created by migration 0002_create_groups
    ROLE_GROUPS = {
        Role.READER: "Readers",
        Role.JOURNALIST: "Journalists",
        Role.EDITOR: "Editors",
    }

    email = models.EmailField("email address", unique=True)
    role = models.CharField(max_length=12, choices=Role.choices,
                            default=Role.READER)

    # Reader-only fields: emptied whenever the role isn't Reader
    subscribed_publishers = models.ManyToManyField(
        "Publisher", blank=True, related_name="subscribers",
    )
    subscribed_journalists = models.ManyToManyField(
        "self",
        symmetrical=False,          # following isn't mutual
        blank=True,
        related_name="followers",
        limit_choices_to={"role": Role.JOURNALIST},
    )

    def save(self, *args, **kwargs):
        """Save, then bring the groups and reader fields in line with the
        role."""
        super().save(*args, **kwargs)
        self._sync_role()

    def _sync_role(self):
        """Put the user in their role's group only, and clear reader-only
        fields for anyone who isn't a reader."""
        role_groups = Group.objects.filter(name__in=self.ROLE_GROUPS.values())
        self.groups.remove(*role_groups.exclude(name=self.group_name))
        group, _ = Group.objects.get_or_create(name=self.group_name)
        self.groups.add(group)
        if not self.is_reader:
            self.subscribed_publishers.clear()
            self.subscribed_journalists.clear()

    # ---- role helpers -------------------------------------------------
    @property
    def group_name(self):
        """The name of the group that matches this user's role."""
        return self.ROLE_GROUPS[self.role]

    @property
    def is_reader(self):
        """True if the user's role is Reader."""
        return self.role == self.Role.READER

    @property
    def is_journalist(self):
        """True if the user's role is Journalist."""
        return self.role == self.Role.JOURNALIST

    @property
    def is_editor(self):
        """True if the user's role is Editor."""
        return self.role == self.Role.EDITOR

    # ---- role-specific data: None when it doesn't apply ------------------
    # (Planning/requirements.md, section 6)
    def get_subscribed_publishers(self):
        """A reader's subscribed publications.

        :returns: The publications, or None if the user isn't a reader
        :rtype: QuerySet of :class:`Publisher` or None
        """
        return self.subscribed_publishers.all() if self.is_reader else None

    def get_subscribed_journalists(self):
        """A reader's subscribed journalists.

        :returns: The journalists, or None if the user isn't a reader
        :rtype: QuerySet of :class:`User` or None
        """
        return self.subscribed_journalists.all() if self.is_reader else None

    def get_independent_articles(self):
        """A journalist's articles that have no publication.

        :returns: The articles, or None if the user isn't a journalist
        :rtype: QuerySet of :class:`Article` or None
        """
        if not self.is_journalist:
            return None
        return self.articles.filter(publisher__isnull=True)

    def get_newsletters(self):
        """A journalist's newsletters.

        :returns: The newsletters, or None if the user isn't a journalist
        :rtype: QuerySet of :class:`Newsletter` or None
        """
        return self.newsletters.all() if self.is_journalist else None


class Publisher(models.Model):
    """A publication, with its editors and journalists.

    Editors create publications and choose their staff on the website
    (publisher_views.py).
    """

    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    website = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    editors = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="edited_publications",
        limit_choices_to={"role": User.Role.EDITOR},
    )
    journalists = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="publications",
        limit_choices_to={"role": User.Role.JOURNALIST},
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        """Show the publication's name."""
        return self.name

    def get_absolute_url(self):
        """The publication's page."""
        return reverse("news:publisher_detail", args=[self.pk])


class AlreadyApproved(Exception):
    """Raised when approving an article that is already approved."""


class ArticleQuerySet(models.QuerySet):
    """Reusable article queries for each role (Planning/data_model.md,
    section 6). Use them as Article.objects.approved() and so on."""

    def approved(self):
        """Articles that editors have approved: the public ones."""
        return self.filter(approved=True)

    def in_editor_scope(self, editor):
        """Articles an editor is responsible for: their publications'
        articles plus independent ones.

        :param editor: The editor
        :type editor: :class:`User`
        :returns: The articles in the editor's scope
        :rtype: :class:`ArticleQuerySet`
        """
        return self.filter(
            Q(publisher__editors=editor) | Q(publisher__isnull=True)
        ).distinct()

    def for_review(self, editor):
        """An editor's review queue: unapproved articles in their scope,
        oldest first.

        :param editor: The editor
        :type editor: :class:`User`
        :returns: The articles waiting for review
        :rtype: :class:`ArticleQuerySet`
        """
        return (self.in_editor_scope(editor).filter(approved=False)
                .order_by("created_at"))

    def subscribed_for(self, reader):
        """Approved articles from a reader's subscribed publications OR
        journalists.

        :param reader: The reader
        :type reader: :class:`User`
        :returns: The reader's feed, each article once
        :rtype: :class:`ArticleQuerySet`
        """
        return self.approved().filter(
            Q(publisher__in=reader.subscribed_publishers.all())
            | Q(author__in=reader.subscribed_journalists.all())
        ).distinct()

    def visible_to(self, user):
        """What a user may open: approved articles, plus a journalist's
        own and an editor's in-scope unapproved articles.

        :param user: Any user, including an anonymous visitor
        :type user: :class:`User` or AnonymousUser
        :returns: The articles the user may see
        :rtype: :class:`ArticleQuerySet`
        """
        condition = Q(approved=True)
        if user.is_authenticated and user.is_journalist:
            condition |= Q(author=user)
        if user.is_authenticated and user.is_editor:
            condition |= Q(publisher__editors=user) | Q(publisher__isnull=True)
        return self.filter(condition).distinct()


class Article(models.Model):
    """A news article by a journalist, independent or for a publication.

    New articles start unapproved; only approved articles are public.
    """

    title = models.CharField(max_length=200)
    content = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="articles",
        limit_choices_to={"role": User.Role.JOURNALIST},
    )
    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="articles",
        help_text="Leave empty for an independent article.",
    )
    approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_articles",
        limit_choices_to={"role": User.Role.EDITOR},
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ArticleQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["approved", "-created_at"],
                         name="article_approved_newest"),
        ]
        permissions = [("approve_article", "Can approve articles")]
        constraints = [
            # approved is True exactly when approved_at is set
            models.CheckConstraint(
                condition=(Q(approved=True, approved_at__isnull=False)
                           | Q(approved=False, approved_at__isnull=True)),
                name="article_approved_has_date",
            ),
        ]

    def __str__(self):
        """Show the article's title."""
        return self.title

    def get_absolute_url(self):
        """The article's page."""
        return reverse("news:article_detail", args=[self.pk])

    def approve(self, editor):
        """Approve the article and announce it.

        The approval is saved in a transaction. Only after it has been
        committed is the ``article_approved`` signal sent, so subscribers
        are never emailed about an approval that was rolled back. The
        signal's receivers (:mod:`news.signals`) email the subscribers and
        POST the article to ``/api/approved/``.

        :param editor: The editor approving the article
        :type editor: :class:`User`
        :raises AlreadyApproved: If the article is already approved
        :returns: What the receivers reported, e.g.
            ``{"email_subscribers": 42, "log_to_api": True}``. Filled in
            when the transaction commits (straight away in normal use)
        :rtype: dict
        """
        from .signals import announce_approval    # avoids a circular import

        results = {}
        with transaction.atomic():
            # Lock the row so two editors can't approve it at the same time
            current = Article.objects.select_for_update().get(pk=self.pk)
            if current.approved:
                raise AlreadyApproved(f"“{self}” is already approved.")
            self.approved = True
            self.approved_at = timezone.now()
            self.approved_by = editor
            self.save(update_fields=["approved", "approved_at",
                                     "approved_by", "updated_at"])
            transaction.on_commit(
                lambda: results.update(announce_approval(self, editor))
            )
        return results

    def clean(self):
        """Check the author is a journalist who belongs to the publication.

        :raises django.core.exceptions.ValidationError: If the author isn't
            a journalist, or doesn't write for the chosen publication
        """
        if self.author_id is None:
            return
        if not self.author.is_journalist:
            raise ValidationError({"author": "The author must be a "
                                             "journalist."})
        if (self.publisher_id is not None and not
                self.publisher.journalists.filter(pk=self.author_id)
                .exists()):
            raise ValidationError({"publisher": "Choose a publication the "
                                                "author writes for."})


class Newsletter(models.Model):
    """A journalist's curated collection of approved articles."""

    title = models.CharField(max_length=200)
    description = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="newsletters",
        limit_choices_to={"role": User.Role.JOURNALIST},
    )
    articles = models.ManyToManyField(
        Article, blank=True, related_name="newsletters",
        limit_choices_to={"approved": True},
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        """Show the newsletter's title."""
        return self.title

    def get_absolute_url(self):
        """The newsletter's page."""
        return reverse("news:newsletter_detail", args=[self.pk])

    def clean(self):
        """The author must be a journalist."""
        if self.author_id is not None and not self.author.is_journalist:
            raise ValidationError({"author": "The author must be a "
                                             "journalist."})


class ApprovalLog(models.Model):
    """One entry per approved article, written by POST /api/approved/."""

    article = models.ForeignKey(
        Article, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="approval_logs",
    )
    # Copied when logged, so the record survives later edits or deletion
    article_title = models.CharField(max_length=200)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        blank=True, related_name="approval_logs",
    )
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        """Show what was approved and when."""
        return f"{self.article_title} ({self.received_at:%d %b %Y %H:%M})"
