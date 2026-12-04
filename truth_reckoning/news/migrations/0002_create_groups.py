"""Create the Readers, Journalists and Editors groups with their
permissions (Planning/access_control_and_security.md, section 2).

Runs with `python manage.py migrate`, so the groups exist on every new
database.
"""

from django.contrib.auth.management import create_permissions
from django.db import migrations

GROUP_PERMISSIONS = {
    "Readers": [
        "view_article", "view_newsletter", "view_publisher",
    ],
    "Journalists": [
        "add_article", "view_article", "change_article", "delete_article",
        "add_newsletter", "view_newsletter", "change_newsletter",
        "delete_newsletter", "view_publisher",
    ],
    "Editors": [
        "view_article", "change_article", "delete_article",
        "approve_article",
        "view_newsletter", "change_newsletter", "delete_newsletter",
        "view_publisher",
    ],
}


def create_groups(apps, schema_editor):
    """Create the three groups and give each its permissions."""
    # Django normally creates permissions after all migrations finish.
    # Create them now so they exist before we look them up.
    app_config = apps.get_app_config("news")
    app_config.models_module = True
    create_permissions(app_config, apps=apps, verbosity=0)

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    for name, codenames in GROUP_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=name)
        group.permissions.set(Permission.objects.filter(
            content_type__app_label="news", codename__in=codenames
        ))


def remove_groups(apps, schema_editor):
    """Undo: delete the three groups."""
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name__in=GROUP_PERMISSIONS).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("news", "0001_initial"),
        ("auth", "__latest__"),
        ("contenttypes", "__latest__"),
    ]

    operations = [
        migrations.RunPython(create_groups, remove_groups),
    ]
