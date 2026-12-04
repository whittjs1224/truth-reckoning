"""python manage.py seed_demo - fill a development database with sample
publications, users, articles and a newsletter, so the site can be tried
out straight away.

Safe to run more than once: anything that already exists is left alone
(including existing users' passwords). Refuses to run when DEBUG is off.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from news.models import Article, Newsletter, Publisher, User

DEFAULT_PASSWORD = "TruthDemo-2026!"

PUBLICATIONS = [
    ("Fox Valley Gazette", "Local news from the Fox River Valley."),
    ("Daily Ledger", "Business and civic affairs."),
]

# username, role, publication they work for (None = independent)
USERS = [
    ("ed_gazette", User.Role.EDITOR, "Fox Valley Gazette"),
    ("ed_ledger", User.Role.EDITOR, "Daily Ledger"),
    ("maya", User.Role.JOURNALIST, "Fox Valley Gazette"),
    ("sam", User.Role.JOURNALIST, "Daily Ledger"),
    ("riley", User.Role.JOURNALIST, None),
    ("ann", User.Role.READER, None),
    ("ben", User.Role.READER, None),
]

# title, author, publication, approved by (None = still a draft)
ARTICLES = [
    ("Library expands weekend hours", "maya", "Fox Valley Gazette",
     "ed_gazette"),
    ("River cleanup draws 300 volunteers", "maya", "Fox Valley Gazette",
     "ed_gazette"),
    ("Council debates new bike lanes", "maya", "Fox Valley Gazette", None),
    ("Main Street bakery celebrates 50 years", "sam", "Daily Ledger",
     "ed_ledger"),
    ("Quarterly budget review delayed", "sam", "Daily Ledger", None),
    ("Why local news still matters", "riley", None, "ed_gazette"),
    ("Notes from a week of town meetings", "riley", None, None),
]

CONTENT = ("This is sample content created by the seed_demo command. "
           "It stands in for a full news story.\n\n"
           "Edit or delete it like any other article.")


class Command(BaseCommand):
    """Create demo data for trying out Truth Reckoning."""

    help = "Create sample publications, users, articles and a newsletter."

    def add_arguments(self, parser):
        """--password sets the password for newly created demo users."""
        parser.add_argument(
            "--password", default=DEFAULT_PASSWORD,
            help=f"Password for new demo users (default: {DEFAULT_PASSWORD})",
        )

    def handle(self, *args, **options):
        """Create everything in one transaction, then report."""
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DJANGO_DEBUG=True, "
                               "so it can't touch a live database.")
        with transaction.atomic():
            publications = self._publications()
            users = self._users(options["password"], publications)
            self._articles(users, publications)
            self._subscriptions_and_newsletter(users, publications)
        self._report(options["password"])

    def _publications(self):
        """Create the publications; returns {name: Publisher}."""
        publications = {}
        for name, description in PUBLICATIONS:
            publications[name], _ = Publisher.objects.get_or_create(
                name=name, defaults={"description": description},
            )
        return publications

    def _users(self, password, publications):
        """Create the users and add staff to their publications; returns
        {username: User}."""
        users = {}
        for username, role, publication in USERS:
            user = User.objects.filter(username=username).first()
            if user is None:
                user = User.objects.create_user(
                    username=username, email=f"{username}@example.com",
                    password=password, role=role,
                )
            elif user.role != role:
                raise CommandError(
                    f"A user called {username!r} already exists with the "
                    f"role {user.get_role_display()}; seed_demo needs it to "
                    f"be {role.label}. Rename or delete that user first."
                )
            users[username] = user
            if publication and role == User.Role.EDITOR:
                publications[publication].editors.add(user)
            elif publication and role == User.Role.JOURNALIST:
                publications[publication].journalists.add(user)
        return users

    def _articles(self, users, publications):
        """Create the articles, approved or as drafts."""
        for title, author, publication, approver in ARTICLES:
            approved = approver is not None
            Article.objects.get_or_create(
                title=title, author=users[author],
                defaults={
                    "content": CONTENT,
                    "publisher": publications.get(publication),
                    "approved": approved,
                    "approved_at": timezone.now() if approved else None,
                    "approved_by": users[approver] if approved else None,
                },
            )

    def _subscriptions_and_newsletter(self, users, publications):
        """ann follows maya; ben follows the Gazette; maya has a
        newsletter of approved articles."""
        users["ann"].subscribed_journalists.add(users["maya"])
        users["ben"].subscribed_publishers.add(
            publications["Fox Valley Gazette"])
        newsletter, _ = Newsletter.objects.get_or_create(
            title="The Valley Weekly", author=users["maya"],
            defaults={"description": "The week's best stories."},
        )
        newsletter.articles.add(*Article.objects.approved()
                                .filter(author=users["maya"]))

    def _report(self, password):
        """Print the demo logins."""
        self.stdout.write(self.style.SUCCESS("Demo data is ready."))
        self.stdout.write(f"New demo users' password: {password}")
        for username, role, publication in USERS:
            where = f" ({publication})" if publication else ""
            self.stdout.write(f"  {username:<11} {role.label}{where}")
