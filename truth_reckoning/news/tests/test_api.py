"""Tests for the REST API (task step 6; Planning/api_design.md section 9).

Each class covers one part of the task's test list, with the successes
and the refusals. The POST that approval makes to /api/approved/ is
replaced with a mock, so no network is used, and emails go to Django's
test outbox (mail.outbox).
"""

from unittest import mock

from django.core import mail
from django.urls import reverse
from rest_framework.test import APITestCase

from news.models import Article, Newsletter

from .helpers import (PASSWORD, make_article, make_editor, make_journalist,
                      make_newsletter, make_publisher, make_reader)

POST = "news.signals.requests.post"


def article_url(article):
    """/api/articles/{id}/"""
    return reverse("api:article-detail", args=[article.pk])


def approve_url(article):
    """/api/articles/{id}/approve/"""
    return reverse("api:article-approve", args=[article.pk])


def titles(response):
    """The article titles in a paginated list response."""
    return {item["title"] for item in response.data["results"]}


class NewsroomTestCase(APITestCase):
    """Two publications, their staff, readers, and some articles."""

    def setUp(self):
        """Create the newsroom.

        Gazette: editor, maya.  Ledger: other_editor, sam.
        ann follows maya; ben follows the Gazette; dan follows nobody.
        """
        self.maya = make_journalist("maya")
        self.sam = make_journalist("sam")
        self.editor = make_editor()
        self.other_editor = make_editor("other_editor")
        self.gazette = make_publisher(editors=[self.editor],
                                      journalists=[self.maya])
        self.ledger = make_publisher(name="Daily Ledger",
                                     editors=[self.other_editor],
                                     journalists=[self.sam])
        self.maya_story = make_article(self.maya, None, "Maya independent",
                                       approved=True)
        self.gazette_story = make_article(self.maya, self.gazette,
                                          "Gazette story", approved=True)
        self.ledger_story = make_article(self.sam, self.ledger,
                                         "Ledger story", approved=True)
        self.draft = make_article(self.maya, self.gazette, "Gazette draft")
        self.ann = make_reader("ann")
        self.ann.subscribed_journalists.add(self.maya)
        self.ben = make_reader("ben")
        self.ben.subscribed_publishers.add(self.gazette)
        self.dan = make_reader("dan")
        self.list_url = reverse("api:article-list")
        self.subscribed_url = reverse("api:article-subscribed")

    def login(self, user):
        """Make the following requests as this user."""
        self.client.force_authenticate(user)


class AuthenticationTests(NewsroomTestCase):
    """Tokens, and what happens without one."""

    def test_token_gives_access(self):
        """POST /api/token/ returns a token that the API accepts."""
        response = self.client.post(reverse("api:token"), {
            "username": "ann", "password": PASSWORD,
        })
        self.assertEqual(response.status_code, 200)
        token = response.data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(self.client.get(self.list_url).status_code, 200)

    def test_wrong_password_gets_400(self):
        """Bad login details at /api/token/ -> 400, no token."""
        response = self.client.post(reverse("api:token"), {
            "username": "ann", "password": "wrong",
        })
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("token", response.data)

    def test_no_token_gets_401(self):
        """Every endpoint needs credentials."""
        for url in (self.list_url, self.subscribed_url,
                    article_url(self.gazette_story),
                    reverse("api:newsletter-list"),
                    reverse("api:publisher-list"), reverse("api:me")):
            self.assertEqual(self.client.get(url).status_code, 401, url)

    def test_bad_token_gets_401(self):
        """An invalid token -> 401."""
        self.client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
        self.assertEqual(self.client.get(self.list_url).status_code, 401)


class ReadingTests(NewsroomTestCase):
    """GET /api/articles/, /api/articles/{id}/ and subscribed/."""

    def test_list_shows_only_approved(self):
        """Every role sees the approved articles and no drafts."""
        for user in (self.dan, self.maya, self.editor):
            self.login(user)
            response = self.client.get(self.list_url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(titles(response), {
                "Maya independent", "Gazette story", "Ledger story"})

    def test_list_filters(self):
        """?publisher=ID and ?journalist=ID narrow the list."""
        self.login(self.dan)
        response = self.client.get(self.list_url,
                                   {"publisher": self.ledger.pk})
        self.assertEqual(titles(response), {"Ledger story"})
        response = self.client.get(self.list_url,
                                   {"journalist": self.maya.pk})
        self.assertEqual(titles(response),
                         {"Maya independent", "Gazette story"})

    def test_bad_filter_gets_400(self):
        """A filter that isn't a number -> 400."""
        self.login(self.dan)
        response = self.client.get(self.list_url, {"publisher": "abc"})
        self.assertEqual(response.status_code, 400)

    def test_reader_gets_subscribed_content_only(self):
        """ann (follows Maya) and ben (follows the Gazette) see only what
        they follow; dan sees nothing; drafts never appear."""
        self.login(self.ann)
        self.assertEqual(titles(self.client.get(self.subscribed_url)),
                         {"Maya independent", "Gazette story"})
        self.login(self.ben)
        self.assertEqual(titles(self.client.get(self.subscribed_url)),
                         {"Gazette story"})
        self.login(self.dan)
        self.assertEqual(self.client.get(self.subscribed_url)
                         .data["count"], 0)

    def test_subscribed_is_for_readers_only(self):
        """Journalists and editors have no subscriptions -> 403."""
        for user in (self.maya, self.editor):
            self.login(user)
            self.assertEqual(
                self.client.get(self.subscribed_url).status_code, 403)

    def test_draft_visibility(self):
        """A draft: 404 for a reader and another publication's editor;
        200 for its journalist and its editor."""
        url = article_url(self.draft)
        for user, expected in ((self.dan, 404), (self.other_editor, 404),
                               (self.sam, 404), (self.maya, 200),
                               (self.editor, 200)):
            self.login(user)
            self.assertEqual(self.client.get(url).status_code, expected,
                             user.username)

    def test_article_fields(self):
        """The response shape from api_design.md 5.1; no emails."""
        self.login(self.dan)
        data = self.client.get(article_url(self.gazette_story)).data
        self.assertEqual(data["author"],
                         {"id": self.maya.pk, "username": "maya"})
        self.assertEqual(data["publisher_name"], "Fox Valley Gazette")
        self.assertTrue(data["approved"])
        self.assertNotIn("email", data["author"])


class CreateArticleTests(NewsroomTestCase):
    """POST /api/articles/ - journalists only."""

    def test_journalist_creates_article(self):
        """201; the caller is the author and it starts unapproved, even if
        the client sends approved=true."""
        self.login(self.maya)
        response = self.client.post(self.list_url, {
            "title": "New library hours", "content": "From January…",
            "publisher": self.gazette.pk, "approved": True,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        article = Article.objects.get(title="New library hours")
        self.assertEqual(article.author, self.maya)
        self.assertFalse(article.approved)
        self.assertIsNone(article.approved_at)

    def test_independent_article(self):
        """publisher null -> an independent article."""
        self.login(self.maya)
        response = self.client.post(self.list_url, {
            "title": "My column", "content": "Thoughts.", "publisher": None,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertIsNone(Article.objects.get(title="My column").publisher)

    def test_readers_and_editors_get_403(self):
        """Only journalists may create articles."""
        for user in (self.dan, self.editor):
            self.login(user)
            response = self.client.post(self.list_url, {
                "title": "Not allowed", "content": "No.",
            }, format="json")
            self.assertEqual(response.status_code, 403, user.username)
        self.assertFalse(Article.objects.filter(title="Not allowed")
                         .exists())

    def test_other_publication_gets_400(self):
        """Maya doesn't write for the Ledger."""
        self.login(self.maya)
        response = self.client.post(self.list_url, {
            "title": "Wrong paper", "content": "No.",
            "publisher": self.ledger.pk,
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("publisher", response.data)

    def test_missing_title_gets_400(self):
        """Required fields are checked."""
        self.login(self.maya)
        response = self.client.post(self.list_url, {"content": "No title"},
                                    format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.data)


class UpdateDeleteTests(NewsroomTestCase):
    """PUT, PATCH and DELETE /api/articles/{id}/."""

    def test_journalist_updates_own_draft(self):
        """200, and the change is saved."""
        self.login(self.maya)
        response = self.client.patch(article_url(self.draft),
                                     {"title": "Draft, revised"},
                                     format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.title, "Draft, revised")

    def test_journalist_edit_returns_approved_article_to_review(self):
        """Editing an approved article clears its approval."""
        self.login(self.maya)
        response = self.client.put(article_url(self.gazette_story), {
            "title": "Gazette story (corrected)", "content": "Fixed.",
            "publisher": self.gazette.pk,
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.gazette_story.refresh_from_db()
        self.assertFalse(self.gazette_story.approved)
        self.assertIsNone(self.gazette_story.approved_at)

    def test_editor_edit_keeps_approval(self):
        """An editor's correction leaves the article published."""
        self.login(self.editor)
        response = self.client.patch(article_url(self.gazette_story),
                                     {"title": "Gazette story (edited)"},
                                     format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.gazette_story.refresh_from_db()
        self.assertTrue(self.gazette_story.approved)
        self.assertEqual(self.gazette_story.author, self.maya)

    def test_other_journalist_gets_403(self):
        """Sam can't change Maya's article."""
        self.login(self.sam)
        response = self.client.patch(article_url(self.gazette_story),
                                     {"title": "Hijacked"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_reader_gets_403(self):
        """Readers can only view."""
        self.login(self.dan)
        self.assertEqual(self.client.delete(
            article_url(self.gazette_story)).status_code, 403)

    def test_editor_deletes_article_in_scope(self):
        """204, and it's gone."""
        self.login(self.editor)
        response = self.client.delete(article_url(self.draft))
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Article.objects.filter(pk=self.draft.pk).exists())

    def test_editor_out_of_scope_gets_403(self):
        """The Gazette's editor can't delete a Ledger article."""
        self.login(self.editor)
        response = self.client.delete(article_url(self.ledger_story))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Article.objects.filter(pk=self.ledger_story.pk)
                        .exists())

    def test_journalist_deletes_own_article(self):
        """204."""
        self.login(self.maya)
        self.assertEqual(
            self.client.delete(article_url(self.draft)).status_code, 204)


@mock.patch(POST)
class ApproveTests(NewsroomTestCase):
    """POST /api/articles/{id}/approve/ and the signal it fires."""

    def approve(self, user, article):
        """POST approve as user, running the after-commit signal."""
        self.login(user)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(approve_url(article))

    def test_editor_approves(self, post):
        """200; the article is approved, subscribers are emailed once
        each, and the approval is posted to /api/approved/."""
        response = self.approve(self.editor, self.draft)
        self.assertEqual(response.status_code, 200, response.data)
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.approved)
        self.assertEqual(self.draft.approved_by, self.editor)
        recipients = sorted(m.to[0] for m in mail.outbox)
        self.assertEqual(recipients, ["ann@example.com", "ben@example.com"])
        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs["json"],
                         {"article": self.draft.pk})

    def test_journalist_cannot_approve(self, post):
        """Not even their own article -> 403, nothing sent."""
        response = self.approve(self.maya, self.draft)
        self.assertEqual(response.status_code, 403)
        self.draft.refresh_from_db()
        self.assertFalse(self.draft.approved)
        self.assertEqual(len(mail.outbox), 0)
        post.assert_not_called()

    def test_reader_cannot_approve(self, post):
        """403."""
        self.assertEqual(self.approve(self.dan, self.draft).status_code,
                         403)

    def test_out_of_scope_editor_gets_403(self, post):
        """The Ledger's editor can't approve a Gazette draft."""
        response = self.approve(self.other_editor, self.draft)
        self.assertEqual(response.status_code, 403)
        self.draft.refresh_from_db()
        self.assertFalse(self.draft.approved)
        post.assert_not_called()

    def test_second_approval_gets_409(self, post):
        """Approving an approved article -> 409, nothing re-sent."""
        response = self.approve(self.editor, self.gazette_story)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(mail.outbox), 0)
        post.assert_not_called()


class NewsletterTests(NewsroomTestCase):
    """/api/newsletters/."""

    def setUp(self):
        """Add one of Maya's newsletters."""
        super().setUp()
        self.newsletter = make_newsletter(self.maya, [self.gazette_story])
        self.list = reverse("api:newsletter-list")
        self.detail = reverse("api:newsletter-detail",
                              args=[self.newsletter.pk])

    def test_everyone_can_read(self):
        """All roles: 200, with the article IDs."""
        for user in (self.dan, self.sam, self.editor):
            self.login(user)
            response = self.client.get(self.detail)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["articles"],
                             [self.gazette_story.pk])

    def test_journalist_creates_newsletter(self):
        """201 from approved articles; the caller is the author."""
        self.login(self.sam)
        response = self.client.post(self.list, {
            "title": "Ledger weekly", "description": "Best of the week.",
            "articles": [self.ledger_story.pk, self.maya_story.pk],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        newsletter = Newsletter.objects.get(title="Ledger weekly")
        self.assertEqual(newsletter.author, self.sam)
        self.assertEqual(newsletter.articles.count(), 2)

    def test_unapproved_article_gets_400(self):
        """Drafts can't go in a newsletter."""
        self.login(self.maya)
        response = self.client.post(self.list, {
            "title": "Sneak peek", "description": "Drafts.",
            "articles": [self.draft.pk],
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("articles", response.data)

    def test_reader_cannot_create_or_edit(self):
        """403 for both."""
        self.login(self.dan)
        self.assertEqual(self.client.post(self.list, {
            "title": "No", "description": "No."}, format="json")
            .status_code, 403)
        self.assertEqual(self.client.patch(self.detail, {"title": "No"},
                                           format="json").status_code, 403)

    def test_other_journalist_cannot_edit(self):
        """Sam can't change Maya's newsletter."""
        self.login(self.sam)
        response = self.client.patch(self.detail, {"title": "Mine now"},
                                     format="json")
        self.assertEqual(response.status_code, 403)

    def test_editor_edits_and_deletes(self):
        """Editors may change any newsletter."""
        self.login(self.other_editor)
        response = self.client.patch(self.detail, {"title": "Edited"},
                                     format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.client.delete(self.detail).status_code, 204)


class PublisherAndProfileTests(NewsroomTestCase):
    """/api/publishers/ and /api/users/me/ (the "None" rule)."""

    def test_publishers_list(self):
        """Each publication with its staff and approved-article count."""
        self.login(self.dan)
        response = self.client.get(reverse("api:publisher-detail",
                                           args=[self.gazette.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["article_count"], 1)
        self.assertEqual(response.data["journalists"],
                         [{"id": self.maya.pk, "username": "maya"}])

    def test_publishers_are_read_only(self):
        """Publications are managed on the website, not the API -> 405."""
        self.login(self.editor)
        response = self.client.post(reverse("api:publisher-list"),
                                    {"name": "New paper"}, format="json")
        self.assertEqual(response.status_code, 405)

    def test_reader_profile(self):
        """Reader fields filled; journalist fields null."""
        self.login(self.ben)
        data = self.client.get(reverse("api:me")).data
        self.assertEqual(data["role"], "reader")
        self.assertEqual(data["subscribed_publishers"], [self.gazette.pk])
        self.assertEqual(data["subscribed_journalists"], [])
        self.assertIsNone(data["articles"])
        self.assertIsNone(data["newsletters"])
        self.assertIsNone(data["publications"])
        self.assertNotIn("email", data)

    def test_journalist_profile(self):
        """Journalist fields filled; reader fields null."""
        self.login(self.maya)
        data = self.client.get(reverse("api:me")).data
        self.assertIsNone(data["subscribed_publishers"])
        self.assertIsNone(data["subscribed_journalists"])
        self.assertEqual(data["articles"], [self.maya_story.pk])
        self.assertEqual(data["newsletters"], [])
        self.assertEqual(data["publications"], [self.gazette.pk])

    def test_editor_profile(self):
        """Editors: publications only; the rest null."""
        self.login(self.editor)
        data = self.client.get(reverse("api:me")).data
        self.assertEqual(data["publications"], [self.gazette.pk])
        for field in ("subscribed_publishers", "subscribed_journalists",
                      "articles", "newsletters"):
            self.assertIsNone(data[field], field)
