"""Tests for the seed_demo management command."""

from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from news.models import Article, Newsletter, Publisher, User

from .helpers import make_reader


def seed():
    """Run seed_demo quietly."""
    call_command("seed_demo", stdout=StringIO())


@override_settings(DEBUG=True)
class SeedDemoTests(TestCase):
    """seed_demo creates a usable newsroom, and only once."""

    def test_creates_demo_data(self):
        """Publications, users in their roles, drafts and approved
        articles, subscriptions and a newsletter."""
        seed()
        self.assertEqual(Publisher.objects.count(), 2)
        maya = User.objects.get(username="maya")
        self.assertTrue(maya.is_journalist)
        self.assertTrue(maya.groups.filter(name="Journalists").exists())
        self.assertEqual(Article.objects.approved().count(), 4)
        self.assertEqual(Article.objects.filter(approved=False).count(), 3)
        ann = User.objects.get(username="ann")
        self.assertEqual(list(ann.subscribed_journalists.all()), [maya])
        self.assertEqual(Newsletter.objects.get().articles.count(), 2)
        self.assertTrue(self.client.login(username="maya",
                                          password="TruthDemo-2026!"))

    def test_running_twice_adds_nothing(self):
        """The second run leaves the counts unchanged."""
        seed()
        counts = (User.objects.count(), Article.objects.count(),
                  Newsletter.objects.count())
        seed()
        self.assertEqual(counts, (User.objects.count(),
                                  Article.objects.count(),
                                  Newsletter.objects.count()))

    def test_role_clash_is_refused(self):
        """An existing 'maya' who isn't a journalist stops the command,
        and nothing is created."""
        make_reader("maya")
        with self.assertRaises(CommandError):
            seed()
        self.assertEqual(Publisher.objects.count(), 0)

    @override_settings(DEBUG=False)
    def test_refuses_without_debug(self):
        """Never runs against a live site."""
        with self.assertRaises(CommandError):
            seed()
        self.assertEqual(Article.objects.count(), 0)
