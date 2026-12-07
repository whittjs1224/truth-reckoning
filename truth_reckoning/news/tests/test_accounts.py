"""Tests for registering, logging in and out, and password reset."""

import re

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from news.models import User

from .helpers import PASSWORD, make_reader

NEW_PASSWORD = "An0ther-G00d-One!"


def register_data(username, role, email=None, password=PASSWORD):
    """A filled-in registration form."""
    return {"role": role, "username": username,
            "email": email or f"{username}@example.com",
            "password1": password, "password2": password}


class RegisterTests(TestCase):
    """Registration creates readers, journalists and editors, each in
    their role's group."""

    def test_reader_registration(self):
        """A reader is created, put in Readers and logged in."""
        response = self.client.post(reverse("accounts:register"),
                                    register_data("dana", "reader"))
        self.assertRedirects(response, reverse("news:home"))
        user = User.objects.get(username="dana")
        self.assertEqual(user.role, User.Role.READER)
        self.assertTrue(user.groups.filter(name="Readers").exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_journalist_registration(self):
        """A journalist is created and put in Journalists."""
        self.client.post(reverse("accounts:register"),
                         register_data("maya", "journalist"))
        user = User.objects.get(username="maya")
        self.assertTrue(user.groups.filter(name="Journalists").exists())

    def test_editor_registration(self):
        """An editor is created, put in Editors (with the approve and
        publication permissions) and taken to the review queue."""
        response = self.client.post(reverse("accounts:register"),
                                    register_data("edie", "editor"))
        self.assertRedirects(response, reverse("news:review_queue"))
        user = User.objects.get(username="edie")
        self.assertEqual(user.role, User.Role.EDITOR)
        self.assertTrue(user.groups.filter(name="Editors").exists())
        self.assertTrue(user.has_perm("news.approve_article"))
        self.assertTrue(user.has_perm("news.add_publisher"))

    def test_unknown_role_is_refused(self):
        """A tampered form asking for a role that doesn't exist is
        refused."""
        response = self.client.post(reverse("accounts:register"),
                                    register_data("sneaky", "admin"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="sneaky").exists())

    def test_duplicate_email_is_refused(self):
        """Emails are unique, ignoring capital letters."""
        make_reader("dana")
        response = self.client.post(
            reverse("accounts:register"),
            register_data("dana2", "reader", email="DANA@example.com"),
        )
        self.assertContains(response, "An account with that email already")


class LoginLogoutTests(TestCase):
    """Logging in and out."""

    def setUp(self):
        """Create a reader."""
        self.reader = make_reader("dana")

    def test_wrong_password_gives_a_general_message(self):
        """The error doesn't say which part was wrong."""
        response = self.client.post(reverse("accounts:login"),
                                    {"username": "dana", "password": "nope"})
        self.assertContains(response, "Invalid username or password.")

    def test_logout_needs_post(self):
        """A link (GET) can't log anyone out."""
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(reverse("accounts:logout"))
                         .status_code, 405)
        self.client.post(reverse("accounts:logout"))
        self.assertNotIn("_auth_user_id", self.client.session)


class PasswordResetTests(TestCase):
    """Django's built-in reset flow, with our templates."""

    def setUp(self):
        """Create a reader."""
        self.reader = make_reader("dana")

    def test_unknown_email_sends_nothing_but_looks_the_same(self):
        """The page doesn't reveal who has an account."""
        url = reverse("accounts:forgot_password")
        known = self.client.post(url, {"email": "dana@example.com"},
                                 follow=True)
        unknown = self.client.post(url, {"email": "nobody@example.com"},
                                   follow=True)
        self.assertContains(known, "Check your email")
        self.assertContains(unknown, "Check your email")
        self.assertEqual(len(mail.outbox), 1)

    def test_full_reset_and_single_use(self):
        """The emailed link sets a new password, and then stops working."""
        self.client.post(reverse("accounts:forgot_password"),
                         {"email": "dana@example.com"})
        link = re.search(r"http://testserver(/reset/\S+/)",
                         mail.outbox[0].body).group(1)
        # The link redirects to a page that holds the token in the session
        form_page = self.client.get(link, follow=True)
        self.assertContains(form_page, "Set a new password")
        set_url = form_page.redirect_chain[-1][0]
        response = self.client.post(set_url, {
            "new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD,
        })
        self.assertRedirects(response, reverse("accounts:reset_complete"))
        self.reader.refresh_from_db()
        self.assertTrue(self.reader.check_password(NEW_PASSWORD))
        again = self.client.get(link, follow=True)
        self.assertContains(again, "This link can")


class ArticleVisibilityTests(TestCase):
    """The home page and article pages show approved articles only."""

    def test_unapproved_article_is_404_for_readers(self):
        """A draft doesn't exist for the public."""
        from .helpers import make_article, make_journalist
        draft = make_article(make_journalist())
        self.client.force_login(make_reader())
        self.assertEqual(self.client.get(draft.get_absolute_url())
                         .status_code, 404)
        self.assertNotContains(self.client.get(reverse("news:home")),
                               draft.title)
