"""Tests for editor review, Article.approve(), the article_approved signal
and the /api/approved/ endpoint.

The POST to /api/approved/ is replaced with a mock, so no network is used.
Tests run inside a transaction, so captureOnCommitCallbacks(execute=True)
runs the after-commit signal explicitly.
"""

from unittest import mock

import requests
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from news.models import AlreadyApproved, ApprovalLog

from .helpers import make_article, make_editor, make_journalist
from .helpers import make_publisher, make_reader

POST = "news.signals.requests.post"


class ApprovalTestCase(TestCase):
    """A publication with an editor, a journalist, followers and drafts."""

    def setUp(self):
        """Create the newsroom."""
        self.maya = make_journalist("maya")
        self.editor = make_editor()
        self.other_editor = make_editor("other_editor")
        self.gazette = make_publisher(editors=[self.editor],
                                      journalists=[self.maya])
        self.ledger = make_publisher(name="Daily Ledger",
                                     editors=[self.other_editor])
        self.draft = make_article(self.maya, self.gazette, "Library hours")
        # ann follows Maya; ben follows the Gazette; cat follows both
        self.ann = make_reader("ann")
        self.ann.subscribed_journalists.add(self.maya)
        self.ben = make_reader("ben")
        self.ben.subscribed_publishers.add(self.gazette)
        self.cat = make_reader("cat")
        self.cat.subscribed_journalists.add(self.maya)
        self.cat.subscribed_publishers.add(self.gazette)
        make_reader("dan")                     # follows nobody

    def approve_via_web(self, user, article=None):
        """Log in as user and POST the approve button, running the
        after-commit signal. Returns the response."""
        self.client.force_login(user)
        url = reverse("news:approve", args=[(article or self.draft).pk])
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(url)


class ReviewQueueTests(ApprovalTestCase):
    """Who sees the queue and what's in it."""

    def test_editor_sees_own_scope(self):
        """Their publications' drafts plus independent drafts."""
        make_article(self.maya, None, "Independent draft")
        ledger_writer = make_journalist("sam")
        self.ledger.journalists.add(ledger_writer)
        make_article(ledger_writer, self.ledger, "Ledger draft")
        self.client.force_login(self.editor)
        response = self.client.get(reverse("news:review_queue"))
        self.assertContains(response, "Library hours")
        self.assertContains(response, "Independent draft")
        self.assertNotContains(response, "Ledger draft")

    def test_non_editors_get_403(self):
        """Journalists and readers can't open the queue."""
        for user in (self.maya, self.ann):
            self.client.force_login(user)
            self.assertEqual(
                self.client.get(reverse("news:review_queue")).status_code,
                403,
            )

    def test_review_page_shows_subscriber_count(self):
        """ann, ben and cat follow Maya or the Gazette: 3 readers."""
        self.client.force_login(self.editor)
        response = self.client.get(reverse("news:review",
                                           args=[self.draft.pk]))
        self.assertContains(response, "3 subscribers")


class ApproveTests(ApprovalTestCase):
    """Approving through the website fires the signal."""

    @mock.patch(POST)
    def test_approval_saves_emails_and_logs(self, post):
        """Approved fields set; each subscriber emailed once; one POST."""
        self.approve_via_web(self.editor)
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.approved)
        self.assertIsNotNone(self.draft.approved_at)
        self.assertEqual(self.draft.approved_by, self.editor)

        recipients = sorted(m.to[0] for m in mail.outbox)
        self.assertEqual(recipients, ["ann@example.com", "ben@example.com",
                                      "cat@example.com"])   # cat only once
        self.assertTrue(all(len(m.to) == 1 for m in mail.outbox))
        self.assertIn("Library hours", mail.outbox[0].subject)

        post.assert_called_once()
        args, kwargs = post.call_args
        self.assertTrue(args[0].endswith("/api/approved/"))
        self.assertEqual(kwargs["json"], {"article": self.draft.pk})
        token = Token.objects.get(user=self.editor)
        self.assertEqual(kwargs["headers"]["Authorization"],
                         f"Token {token.key}")
        self.assertIn("timeout", kwargs)

    @mock.patch(POST, side_effect=requests.ConnectionError("down"))
    def test_failed_post_keeps_the_approval(self, post):
        """If /api/approved/ can't be reached, the article stays approved
        and the subscribers are still emailed."""
        self.approve_via_web(self.editor)
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.approved)
        self.assertEqual(len(mail.outbox), 3)

    @mock.patch(POST)
    def test_editor_outside_scope_cannot_approve(self, post):
        """Another publication's editor gets 404; nothing is sent."""
        response = self.approve_via_web(self.other_editor)
        self.assertEqual(response.status_code, 404)
        self.draft.refresh_from_db()
        self.assertFalse(self.draft.approved)
        self.assertEqual(len(mail.outbox), 0)
        post.assert_not_called()

    @mock.patch(POST)
    def test_journalist_cannot_approve_own_article(self, post):
        """Journalists don't have approve_article: 403."""
        response = self.approve_via_web(self.maya)
        self.assertEqual(response.status_code, 403)
        self.draft.refresh_from_db()
        self.assertFalse(self.draft.approved)
        post.assert_not_called()

    @mock.patch(POST)
    def test_approving_twice_sends_nothing_more(self, post):
        """A second approval is refused; no more emails or POSTs."""
        self.approve_via_web(self.editor)
        self.approve_via_web(self.editor)
        self.assertEqual(len(mail.outbox), 3)
        post.assert_called_once()

    def test_approve_needs_post(self):
        """A link (GET) can't approve anything."""
        self.client.force_login(self.editor)
        response = self.client.get(reverse("news:approve",
                                           args=[self.draft.pk]))
        self.assertEqual(response.status_code, 405)

    @mock.patch(POST)
    def test_approve_method_raises_if_already_approved(self, post):
        """Article.approve() itself refuses a second approval."""
        with self.captureOnCommitCallbacks(execute=True):
            self.draft.approve(self.editor)
        with self.assertRaises(AlreadyApproved):
            self.draft.approve(self.editor)

    @mock.patch(POST)
    def test_no_subscribers_no_emails(self, post):
        """An article nobody follows is approved without emails."""
        loner = make_journalist("loner")
        article = make_article(loner, None, "Quiet story")
        self.approve_via_web(self.editor, article)
        article.refresh_from_db()
        self.assertTrue(article.approved)
        self.assertEqual(len(mail.outbox), 0)
        post.assert_called_once()


class ApprovedEndpointTests(APITestCase):
    """POST and GET /api/approved/ (editors only)."""

    def setUp(self):
        """An editor, a reader, an approved article and a draft."""
        self.editor = make_editor()
        self.reader = make_reader()
        writer = make_journalist()
        self.approved = make_article(writer, title="Approved story",
                                     approved=True)
        self.draft = make_article(writer, title="Draft story")
        self.url = reverse("api:approved")

    def test_editor_logs_an_approved_article(self):
        """201, with the title copied and the editor recorded."""
        self.client.force_authenticate(self.editor)
        response = self.client.post(self.url, {"article": self.approved.pk},
                                    format="json")
        self.assertEqual(response.status_code, 201, response.data)
        entry = ApprovalLog.objects.get()
        self.assertEqual(entry.article_title, "Approved story")
        self.assertEqual(entry.approved_by, self.editor)

    def test_draft_cannot_be_logged(self):
        """An unapproved article -> 400."""
        self.client.force_authenticate(self.editor)
        response = self.client.post(self.url, {"article": self.draft.pk},
                                    format="json")
        self.assertEqual(response.status_code, 400)

    def test_reader_gets_403(self):
        """Only editors may write to the log."""
        self.client.force_authenticate(self.reader)
        response = self.client.post(self.url, {"article": self.approved.pk},
                                    format="json")
        self.assertEqual(response.status_code, 403)

    def test_no_token_gets_401(self):
        """No credentials -> 401."""
        response = self.client.post(self.url, {"article": self.approved.pk},
                                    format="json")
        self.assertEqual(response.status_code, 401)

    def test_token_from_api_token_works(self):
        """POST /api/token/ gives a token that the endpoint accepts."""
        from .helpers import PASSWORD
        token = self.client.post(reverse("api:token"), {
            "username": "editor", "password": PASSWORD,
        }).data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(self.client.get(self.url).status_code, 200)
