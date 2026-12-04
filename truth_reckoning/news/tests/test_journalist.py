"""Tests for the journalist dashboard, writing and editing articles and
newsletters, and sending newsletters."""

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from news.models import Article, Newsletter

from .helpers import make_article, make_editor, make_journalist
from .helpers import make_newsletter, make_publisher, make_reader


class JournalistTestCase(TestCase):
    """Two journalists, two publications and an editor of one."""

    def setUp(self):
        """Create the newsroom."""
        self.maya = make_journalist("maya")
        self.sam = make_journalist("sam")
        self.editor = make_editor()
        self.gazette = make_publisher(editors=[self.editor],
                                      journalists=[self.maya])
        self.ledger = make_publisher(name="Daily Ledger",
                                     journalists=[self.sam])

    def article_data(self, **changes):
        """A filled-in article form."""
        data = {"title": "Library hours", "publisher": "",
                "content": "Starting in January..."}
        data.update(changes)
        return data


class DashboardAccessTests(JournalistTestCase):
    """The dashboard is for journalists only."""

    def test_journalist_sees_own_articles(self):
        """Own articles appear with their status; others' don't."""
        make_article(self.maya, title="Maya's draft")
        make_article(self.sam, title="Sam's draft")
        self.client.force_login(self.maya)
        response = self.client.get(reverse("news:dashboard"))
        self.assertContains(response, "Maya&#x27;s draft")
        self.assertContains(response, "Waiting for review")
        self.assertNotContains(response, "Sam&#x27;s draft")

    def test_other_roles_get_403(self):
        """Readers and editors can't open the dashboard."""
        for user in (make_reader(), self.editor):
            self.client.force_login(user)
            response = self.client.get(reverse("news:dashboard"))
            self.assertEqual(response.status_code, 403)


class ArticleWritingTests(JournalistTestCase):
    """Creating, editing and deleting articles."""

    def test_create_independent_article(self):
        """New articles belong to the writer and start unapproved."""
        self.client.force_login(self.maya)
        response = self.client.post(reverse("news:article_create"),
                                    self.article_data(approved="on"))
        self.assertRedirects(response, reverse("news:dashboard"))
        article = Article.objects.get(title="Library hours")
        self.assertEqual(article.author, self.maya)
        self.assertIsNone(article.publisher)
        self.assertFalse(article.approved)

    def test_create_for_own_publication(self):
        """A journalist can choose a publication they write for."""
        self.client.force_login(self.maya)
        self.client.post(reverse("news:article_create"),
                         self.article_data(publisher=self.gazette.pk))
        self.assertEqual(Article.objects.get().publisher, self.gazette)

    def test_cannot_choose_another_publication(self):
        """A publication the journalist isn't in is refused."""
        self.client.force_login(self.maya)
        response = self.client.post(
            reverse("news:article_create"),
            self.article_data(publisher=self.ledger.pk),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Article.objects.exists())

    def test_readers_cannot_write(self):
        """No add_article permission -> 403."""
        self.client.force_login(make_reader())
        response = self.client.get(reverse("news:article_create"))
        self.assertEqual(response.status_code, 403)

    def test_editing_approved_article_sends_it_back(self):
        """A journalist's edit of a published article un-approves it."""
        article = make_article(self.maya, approved=True)
        self.client.force_login(self.maya)
        self.client.post(reverse("news:article_update", args=[article.pk]),
                         self.article_data(title="Updated title"))
        article.refresh_from_db()
        self.assertEqual(article.title, "Updated title")
        self.assertFalse(article.approved)
        self.assertIsNone(article.approved_at)

    def test_editor_edit_keeps_approval(self):
        """An editor's correction doesn't un-approve the article."""
        article = make_article(self.maya, self.gazette, approved=True)
        self.client.force_login(self.editor)
        self.client.post(
            reverse("news:article_update", args=[article.pk]),
            self.article_data(title="Corrected", publisher=self.gazette.pk),
        )
        article.refresh_from_db()
        self.assertEqual(article.title, "Corrected")
        self.assertTrue(article.approved)

    def test_cannot_edit_someone_elses_article(self):
        """Another journalist's article doesn't exist for you (404)."""
        article = make_article(self.sam)
        self.client.force_login(self.maya)
        response = self.client.post(
            reverse("news:article_update", args=[article.pk]),
            self.article_data(title="Hacked"),
        )
        self.assertEqual(response.status_code, 404)
        article.refresh_from_db()
        self.assertNotEqual(article.title, "Hacked")

    def test_editor_outside_scope_gets_404(self):
        """An editor can't edit another publication's article."""
        article = make_article(self.sam, self.ledger)
        self.client.force_login(self.editor)
        response = self.client.get(reverse("news:article_update",
                                           args=[article.pk]))
        self.assertEqual(response.status_code, 404)

    def test_delete_needs_post(self):
        """Opening the delete page deletes nothing; POST does."""
        article = make_article(self.maya)
        self.client.force_login(self.maya)
        url = reverse("news:article_delete", args=[article.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Article.objects.filter(pk=article.pk).exists())
        self.client.post(url)
        self.assertFalse(Article.objects.filter(pk=article.pk).exists())


class NewsletterTests(JournalistTestCase):
    """Creating, editing and sending newsletters."""

    def setUp(self):
        """An approved article and a draft."""
        super().setUp()
        self.published = make_article(self.maya, title="Published",
                                      approved=True)
        self.draft = make_article(self.maya, title="Draft")

    def test_create_with_approved_articles(self):
        """A journalist builds a newsletter from published articles."""
        self.client.force_login(self.maya)
        self.client.post(reverse("news:newsletter_create"), {
            "title": "Week in review", "description": "The week.",
            "articles": [self.published.pk],
        })
        newsletter = Newsletter.objects.get()
        self.assertEqual(newsletter.author, self.maya)
        self.assertEqual(list(newsletter.articles.all()), [self.published])

    def test_unapproved_article_is_refused(self):
        """A draft can't be put in a newsletter."""
        self.client.force_login(self.maya)
        response = self.client.post(reverse("news:newsletter_create"), {
            "title": "Week in review", "description": "The week.",
            "articles": [self.draft.pk],
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Newsletter.objects.exists())

    def test_editor_can_edit_any_newsletter(self):
        """Editors may update newsletters (FR-29)."""
        newsletter = make_newsletter(self.maya, [self.published])
        self.client.force_login(self.editor)
        self.client.post(
            reverse("news:newsletter_update", args=[newsletter.pk]),
            {"title": "Edited", "description": "x",
             "articles": [self.published.pk]},
        )
        newsletter.refresh_from_db()
        self.assertEqual(newsletter.title, "Edited")

    def test_reader_cannot_edit(self):
        """Readers get 403."""
        newsletter = make_newsletter(self.maya)
        self.client.force_login(make_reader())
        response = self.client.get(reverse("news:newsletter_update",
                                           args=[newsletter.pk]))
        self.assertEqual(response.status_code, 403)

    def test_send_emails_each_follower_separately(self):
        """One email per follower; nobody sees the others' addresses."""
        newsletter = make_newsletter(self.maya, [self.published])
        for name in ("ann", "ben"):
            make_reader(name).subscribed_journalists.add(self.maya)
        make_reader("cat")                       # doesn't follow Maya
        self.client.force_login(self.maya)
        self.client.post(reverse("news:newsletter_send",
                                 args=[newsletter.pk]))
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(sorted(m.to[0] for m in mail.outbox),
                         ["ann@example.com", "ben@example.com"])
        self.assertTrue(all(len(m.to) == 1 for m in mail.outbox))
        self.assertIn("Published", mail.outbox[0].body)

    def test_only_the_author_can_send(self):
        """Another journalist gets 404; sending needs POST."""
        newsletter = make_newsletter(self.maya)
        self.client.force_login(self.sam)
        url = reverse("news:newsletter_send", args=[newsletter.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 405)
