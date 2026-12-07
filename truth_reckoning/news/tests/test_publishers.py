"""Tests for managing publications on the website (publisher_views.py):
editors create publications, choose their editors and journalists, and
delete them while they have no articles.
"""

from django.test import TestCase
from django.urls import reverse

from news.forms import ArticleForm
from news.models import Article, Publisher

from .helpers import (make_article, make_editor, make_journalist,
                      make_publisher, make_reader)


def publication_data(name="Riverside Times", editors=(), journalists=(),
                     **extra):
    """A filled-in publication form."""
    data = {"name": name, "description": "News from the riverside.",
            "website": "", "editors": [user.pk for user in editors],
            "journalists": [user.pk for user in journalists]}
    data.update(extra)
    return data


class PublisherPageTestCase(TestCase):
    """Two editors, two journalists, a reader, and the Gazette (edited by
    `editor`, with maya writing for it)."""

    def setUp(self):
        """Create the newsroom."""
        self.editor = make_editor()
        self.other_editor = make_editor("other_editor")
        self.maya = make_journalist("maya")
        self.sam = make_journalist("sam")
        self.reader = make_reader()
        self.gazette = make_publisher(editors=[self.editor],
                                      journalists=[self.maya])
        self.create_url = reverse("news:publisher_create")
        self.edit_url = reverse("news:publisher_update",
                                args=[self.gazette.pk])
        self.delete_url = reverse("news:publisher_delete",
                                  args=[self.gazette.pk])


class CreatePublicationTests(PublisherPageTestCase):
    """/publishers/new/"""

    def test_editor_creates_publication(self):
        """The creator becomes an editor, and the chosen staff are
        saved."""
        self.client.force_login(self.other_editor)
        response = self.client.post(self.create_url, publication_data(
            editors=[self.other_editor], journalists=[self.sam]))
        publication = Publisher.objects.get(name="Riverside Times")
        self.assertRedirects(response, publication.get_absolute_url())
        self.assertEqual(list(publication.editors.all()),
                         [self.other_editor])
        self.assertEqual(list(publication.journalists.all()), [self.sam])

    def test_creator_is_always_an_editor(self):
        """Even if they only tick someone else."""
        self.client.force_login(self.other_editor)
        self.client.post(self.create_url,
                         publication_data(editors=[self.editor]))
        publication = Publisher.objects.get(name="Riverside Times")
        self.assertEqual(set(publication.editors.all()),
                         {self.editor, self.other_editor})

    def test_journalists_and_readers_get_403(self):
        """Only editors can create publications."""
        for user in (self.maya, self.reader):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.create_url).status_code,
                             403)
            response = self.client.post(self.create_url,
                                        publication_data(editors=[user]))
            self.assertEqual(response.status_code, 403)
        self.assertFalse(Publisher.objects.filter(name="Riverside Times")
                         .exists())

    def test_visitor_is_sent_to_login(self):
        """Not logged in -> the login page."""
        response = self.client.get(self.create_url)
        self.assertRedirects(response, f"{reverse('accounts:login')}"
                                       f"?next={self.create_url}")

    def test_duplicate_name_is_refused(self):
        """Names are unique, ignoring capital letters."""
        self.client.force_login(self.editor)
        response = self.client.post(self.create_url, publication_data(
            name="fox valley GAZETTE", editors=[self.editor]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertEqual(Publisher.objects.count(), 1)

    def test_staff_must_have_the_right_role(self):
        """A journalist can't be made an editor, nor a reader a
        journalist."""
        self.client.force_login(self.editor)
        response = self.client.post(self.create_url, publication_data(
            editors=[self.maya], journalists=[self.reader]))
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn("editors", form.errors)
        self.assertIn("journalists", form.errors)
        self.assertFalse(Publisher.objects.filter(name="Riverside Times")
                         .exists())


class EditPublicationTests(PublisherPageTestCase):
    """/publishers/<id>/edit/"""

    def test_editor_assigns_staff(self):
        """Adding sam as a journalist lets him write for it."""
        self.client.force_login(self.editor)
        response = self.client.post(self.edit_url, publication_data(
            name="Fox Valley Gazette", editors=[self.editor],
            journalists=[self.maya, self.sam]))
        self.assertRedirects(response, self.gazette.get_absolute_url())
        self.assertIn(self.sam, self.gazette.journalists.all())
        form = ArticleForm(instance=Article(author=self.sam))
        self.assertIn(self.gazette, form.fields["publisher"].queryset)

    def test_editor_adds_another_editor(self):
        """The new editor can then review the publication's drafts."""
        draft = make_article(self.maya, self.gazette, "Gazette draft")
        self.client.force_login(self.editor)
        self.client.post(self.edit_url, publication_data(
            name="Fox Valley Gazette",
            editors=[self.editor, self.other_editor],
            journalists=[self.maya]))
        self.client.force_login(self.other_editor)
        response = self.client.get(reverse("news:review_queue"))
        self.assertContains(response, draft.title)

    def test_at_least_one_editor_is_required(self):
        """Unticking every editor is refused."""
        self.client.force_login(self.editor)
        response = self.client.post(self.edit_url, publication_data(
            name="Fox Valley Gazette", journalists=[self.maya]))
        self.assertContains(response, "Choose at least one editor.")
        self.assertIn(self.editor, self.gazette.editors.all())

    def test_other_editor_gets_404(self):
        """Editors can only manage their own publications."""
        self.client.force_login(self.other_editor)
        self.assertEqual(self.client.get(self.edit_url).status_code, 404)
        response = self.client.post(self.edit_url, publication_data(
            name="Taken over", editors=[self.other_editor]))
        self.assertEqual(response.status_code, 404)
        self.gazette.refresh_from_db()
        self.assertEqual(self.gazette.name, "Fox Valley Gazette")

    def test_journalist_gets_403(self):
        """Even a journalist of the publication can't change it."""
        self.client.force_login(self.maya)
        self.assertEqual(self.client.get(self.edit_url).status_code, 403)

    def test_manage_buttons_only_for_its_editors(self):
        """The publication page shows Edit and Delete to its editors."""
        page = self.gazette.get_absolute_url()
        self.client.force_login(self.editor)
        self.assertContains(self.client.get(page), self.edit_url)
        self.client.force_login(self.other_editor)
        self.assertNotContains(self.client.get(page), self.edit_url)

    def test_removed_journalist_keeps_publication_on_edit(self):
        """A journalist removed from a publication isn't silently moved
        to Independent when editing an old article: they must choose."""
        article = make_article(self.maya, self.gazette, "Old story")
        self.gazette.journalists.remove(self.maya)
        form = ArticleForm(instance=article)
        self.assertIn(self.gazette, form.fields["publisher"].queryset)
        form = ArticleForm(
            {"title": "Old story", "content": "Text.",
             "publisher": self.gazette.pk},
            instance=article,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("publisher", form.errors)


class DeletePublicationTests(PublisherPageTestCase):
    """/publishers/<id>/delete/"""

    def test_editor_deletes_empty_publication(self):
        """No articles -> deleted."""
        self.client.force_login(self.editor)
        response = self.client.post(self.delete_url)
        self.assertRedirects(response, reverse("news:publisher_list"))
        self.assertFalse(Publisher.objects.filter(pk=self.gazette.pk)
                         .exists())

    def test_publication_with_articles_is_kept(self):
        """Its articles would lose their publication, so it's refused."""
        make_article(self.maya, self.gazette, "Gazette story",
                     approved=True)
        self.client.force_login(self.editor)
        self.assertContains(self.client.get(self.delete_url),
                            "can't be deleted yet")
        self.client.post(self.delete_url)
        self.assertTrue(Publisher.objects.filter(pk=self.gazette.pk)
                        .exists())

    def test_other_editor_gets_404(self):
        """Only its own editors can delete it."""
        self.client.force_login(self.other_editor)
        self.assertEqual(self.client.post(self.delete_url).status_code, 404)
        self.assertTrue(Publisher.objects.filter(pk=self.gazette.pk)
                        .exists())

    def test_reader_gets_403(self):
        """Readers can't delete publications."""
        self.client.force_login(self.reader)
        self.assertEqual(self.client.post(self.delete_url).status_code, 403)
