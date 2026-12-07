"""Tests for the models: roles and groups, the "None" rule, article
rules and the article queries."""

from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from news.models import Article, User

from .helpers import make_article, make_editor, make_journalist
from .helpers import make_publisher, make_reader


def group_names(user):
    """The names of a user's groups."""
    return set(user.groups.values_list("name", flat=True))


class RoleAndGroupTests(TestCase):
    """Saving a user keeps role and group in step (FR-7)."""

    def test_each_role_gets_its_group(self):
        """Readers, journalists and editors land in their own group."""
        self.assertEqual(group_names(make_reader()), {"Readers"})
        self.assertEqual(group_names(make_journalist()), {"Journalists"})
        self.assertEqual(group_names(make_editor()), {"Editors"})

    def test_changing_role_moves_group(self):
        """A journalist promoted to editor leaves Journalists."""
        user = make_journalist()
        user.role = User.Role.EDITOR
        user.save()
        self.assertEqual(group_names(user), {"Editors"})

    def test_subscriptions_cleared_when_not_a_reader(self):
        """A reader who becomes a journalist loses their subscriptions."""
        reader = make_reader()
        reader.subscribed_journalists.add(make_journalist())
        reader.subscribed_publishers.add(make_publisher())
        reader.role = User.Role.JOURNALIST
        reader.save()
        self.assertFalse(reader.subscribed_journalists.exists())
        self.assertFalse(reader.subscribed_publishers.exists())


class NoneRuleTests(TestCase):
    """Fields that don't apply to a role return None (requirements §6)."""

    def test_journalist_has_no_reader_data(self):
        """A journalist's subscriptions are None."""
        journalist = make_journalist()
        self.assertIsNone(journalist.get_subscribed_publishers())
        self.assertIsNone(journalist.get_subscribed_journalists())
        self.assertIsNotNone(journalist.get_independent_articles())

    def test_reader_has_no_journalist_data(self):
        """A reader's articles and newsletters are None."""
        reader = make_reader()
        self.assertIsNone(reader.get_independent_articles())
        self.assertIsNone(reader.get_newsletters())
        self.assertIsNotNone(reader.get_subscribed_publishers())

    def test_independent_articles(self):
        """Only articles without a publication count as independent."""
        journalist = make_journalist()
        publisher = make_publisher(journalists=[journalist])
        own = make_article(journalist, title="Independent piece")
        make_article(journalist, publisher=publisher, title="Gazette piece")
        self.assertEqual(list(journalist.get_independent_articles()), [own])


class GroupPermissionTests(TestCase):
    """Migrations 0002 and 0003 give each group the planned
    permissions."""

    def codenames(self, name):
        """The permission codenames of a group."""
        return set(Group.objects.get(name=name)
                   .permissions.values_list("codename", flat=True))

    def test_readers_only_view(self):
        """Readers can view, nothing more."""
        self.assertEqual(self.codenames("Readers"),
                         {"view_article", "view_newsletter",
                          "view_publisher"})

    def test_only_editors_approve(self):
        """approve_article belongs to Editors only."""
        self.assertIn("approve_article", self.codenames("Editors"))
        self.assertNotIn("approve_article", self.codenames("Journalists"))
        self.assertNotIn("add_article", self.codenames("Editors"))

    def test_only_editors_manage_publications(self):
        """Migration 0003: add, change and delete publisher belong to
        Editors only."""
        manage = {"add_publisher", "change_publisher", "delete_publisher"}
        self.assertTrue(manage <= self.codenames("Editors"))
        self.assertFalse(manage & self.codenames("Journalists"))
        self.assertFalse(manage & self.codenames("Readers"))

    def test_journalists_create(self):
        """Journalists can add articles and newsletters."""
        self.assertTrue({"add_article", "add_newsletter"}
                        <= self.codenames("Journalists"))


class ArticleRuleTests(TestCase):
    """Article validation and database rules."""

    def setUp(self):
        """A journalist and a publication they don't belong to."""
        self.journalist = make_journalist()
        self.other_publication = make_publisher(name="Daily Ledger")

    def test_author_must_be_a_journalist(self):
        """An editor can't be an article's author."""
        article = Article(author=make_editor(), title="x", content="y")
        with self.assertRaises(ValidationError):
            article.full_clean()

    def test_author_must_belong_to_the_publication(self):
        """A journalist can't publish for a publication they're not in."""
        article = Article(author=self.journalist, title="x", content="y",
                          publisher=self.other_publication)
        with self.assertRaises(ValidationError) as caught:
            article.full_clean()
        self.assertIn("publisher", caught.exception.message_dict)

    def test_approved_needs_a_date(self):
        """The database refuses approved=True without approved_at."""
        with self.assertRaises(IntegrityError), transaction.atomic():
            Article.objects.create(author=self.journalist, title="x",
                                   content="y", approved=True)

    def test_journalist_with_articles_cannot_be_deleted(self):
        """PROTECT keeps articles' authorship."""
        make_article(self.journalist)
        with self.assertRaises(ProtectedError):
            self.journalist.delete()


class ArticleQueryTests(TestCase):
    """The reusable queries on Article.objects."""

    def setUp(self):
        """Two publications, an editor of one, two journalists."""
        self.maya = make_journalist("maya")
        self.sam = make_journalist("sam")
        self.editor = make_editor()
        self.gazette = make_publisher(editors=[self.editor],
                                      journalists=[self.maya])
        self.ledger = make_publisher(name="Daily Ledger",
                                     journalists=[self.sam])
        self.gazette_draft = make_article(self.maya, self.gazette,
                                          "Gazette draft")
        self.ledger_draft = make_article(self.sam, self.ledger,
                                         "Ledger draft")
        self.independent_draft = make_article(self.sam, None,
                                              "Independent draft")
        self.published = make_article(self.maya, self.gazette,
                                      "Published", approved=True)

    def titles(self, queryset):
        """The titles in a queryset, as a set."""
        return set(queryset.values_list("title", flat=True))

    def test_review_queue(self):
        """Own publications' drafts plus independent drafts only."""
        self.assertEqual(self.titles(Article.objects.for_review(self.editor)),
                         {"Gazette draft", "Independent draft"})

    def test_public_sees_only_approved(self):
        """Approved articles only, for a reader."""
        self.assertEqual(
            self.titles(Article.objects.visible_to(make_reader())),
            {"Published"},
        )

    def test_journalist_sees_own_drafts(self):
        """A journalist also sees their own unapproved work."""
        self.assertEqual(self.titles(Article.objects.visible_to(self.sam)),
                         {"Published", "Ledger draft", "Independent draft"})

    def test_subscribed_articles(self):
        """Approved articles from followed journalists or publications."""
        reader = make_reader()
        reader.subscribed_journalists.add(self.sam)
        independent = make_article(self.sam, None, "Sam published",
                                   approved=True)
        self.assertEqual(list(Article.objects.subscribed_for(reader)),
                         [independent])
        reader.subscribed_publishers.add(self.gazette)
        self.assertEqual(self.titles(Article.objects.subscribed_for(reader)),
                         {"Sam published", "Published"})
