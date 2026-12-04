"""Tests for the reading pages, following, My feed and Subscriptions."""

from django.test import TestCase
from django.urls import reverse

from .helpers import make_article, make_editor, make_journalist
from .helpers import make_newsletter, make_publisher, make_reader


class ReadingTestCase(TestCase):
    """A publication, two journalists, published and draft articles."""

    def setUp(self):
        """Create the newsroom."""
        self.maya = make_journalist("maya")
        self.sam = make_journalist("sam")
        self.gazette = make_publisher(journalists=[self.maya])
        self.gazette_story = make_article(self.maya, self.gazette,
                                          "Gazette story", approved=True)
        self.sam_story = make_article(self.sam, None, "Sam story",
                                      approved=True)
        self.draft = make_article(self.maya, self.gazette, "Secret draft")
        self.reader = make_reader()


class PublicPageTests(ReadingTestCase):
    """Everyone sees approved articles only."""

    def test_home_lists_approved_articles(self):
        """Published stories appear; drafts don't."""
        response = self.client.get(reverse("news:home"))
        self.assertContains(response, "Gazette story")
        self.assertContains(response, "Sam story")
        self.assertNotContains(response, "Secret draft")

    def test_publisher_page(self):
        """A publication's page lists its approved articles only."""
        response = self.client.get(self.gazette.get_absolute_url())
        self.assertContains(response, "Gazette story")
        self.assertNotContains(response, "Sam story")
        self.assertNotContains(response, "Secret draft")

    def test_journalist_page(self):
        """A journalist's page lists their approved articles."""
        response = self.client.get(reverse("news:journalist_detail",
                                           args=[self.sam.pk]))
        self.assertContains(response, "Sam story")
        self.assertNotContains(response, "Gazette story")

    def test_only_journalists_have_a_page(self):
        """A reader's or editor's ID gives 404."""
        for user in (self.reader, make_editor()):
            response = self.client.get(reverse("news:journalist_detail",
                                               args=[user.pk]))
            self.assertEqual(response.status_code, 404)

    def test_newsletter_shows_only_approved_articles(self):
        """A draft inside a newsletter isn't shown."""
        newsletter = make_newsletter(self.maya,
                                     [self.gazette_story, self.draft])
        response = self.client.get(newsletter.get_absolute_url())
        self.assertContains(response, "Gazette story")
        self.assertNotContains(response, "Secret draft")

    def test_search(self):
        """?q= matches headlines."""
        response = self.client.get(reverse("news:home"), {"q": "gazette"})
        self.assertContains(response, "Gazette story")
        self.assertNotContains(response, "Sam story")


class FollowTests(ReadingTestCase):
    """Readers follow and unfollow publications and journalists."""

    def test_follow_and_unfollow_a_journalist(self):
        """The same button follows, then unfollows."""
        self.client.force_login(self.reader)
        url = reverse("news:toggle_journalist", args=[self.sam.pk])
        self.client.post(url)
        self.assertTrue(self.reader.subscribed_journalists
                        .filter(pk=self.sam.pk).exists())
        self.client.post(url)
        self.assertFalse(self.reader.subscribed_journalists.exists())

    def test_follow_a_publication(self):
        """Following a publication adds it to the reader's subscriptions."""
        self.client.force_login(self.reader)
        self.client.post(reverse("news:toggle_publisher",
                                 args=[self.gazette.pk]))
        self.assertTrue(self.reader.subscribed_publishers
                        .filter(pk=self.gazette.pk).exists())

    def test_following_needs_post(self):
        """A link (GET) can't follow anyone."""
        self.client.force_login(self.reader)
        response = self.client.get(reverse("news:toggle_journalist",
                                           args=[self.sam.pk]))
        self.assertEqual(response.status_code, 405)

    def test_only_readers_can_follow(self):
        """A journalist trying to follow gets 403."""
        self.client.force_login(self.maya)
        response = self.client.post(reverse("news:toggle_journalist",
                                            args=[self.sam.pk]))
        self.assertEqual(response.status_code, 403)

    def test_cannot_follow_a_non_journalist(self):
        """Following an editor's ID gives 404."""
        self.client.force_login(self.reader)
        response = self.client.post(reverse("news:toggle_journalist",
                                            args=[make_editor().pk]))
        self.assertEqual(response.status_code, 404)


class FeedTests(ReadingTestCase):
    """My feed and Subscriptions are for readers only."""

    def test_feed_shows_only_subscriptions(self):
        """Following the Gazette shows its stories, not Sam's."""
        self.reader.subscribed_publishers.add(self.gazette)
        self.client.force_login(self.reader)
        response = self.client.get(reverse("news:feed"))
        self.assertContains(response, "Gazette story")
        self.assertNotContains(response, "Sam story")
        self.assertNotContains(response, "Secret draft")

    def test_empty_feed_explains_what_to_do(self):
        """With no subscriptions, the feed says how to follow."""
        self.client.force_login(self.reader)
        self.assertContains(self.client.get(reverse("news:feed")),
                            "Your feed is empty")

    def test_visitor_is_sent_to_log_in(self):
        """Not logged in -> the login page."""
        url = reverse("news:feed")
        response = self.client.get(url)
        self.assertRedirects(response,
                             f"{reverse('accounts:login')}?next={url}")

    def test_journalist_gets_403(self):
        """The feed is for readers only."""
        self.client.force_login(self.maya)
        self.assertEqual(self.client.get(reverse("news:feed")).status_code,
                         403)

    def test_subscriptions_page(self):
        """Lists what the reader follows."""
        self.reader.subscribed_journalists.add(self.sam)
        self.client.force_login(self.reader)
        response = self.client.get(reverse("news:subscriptions"))
        self.assertContains(response, "sam")
        self.assertContains(response, "Unfollow")
