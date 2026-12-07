"""Let editors create and manage publications on the website.

Gives the Editors group the add, change and delete permissions for
Publisher (Planning/access_control_and_security.md, section 2). Which
publications an editor may change is limited in permissions.py to the
ones they are an editor of.
"""

from django.contrib.auth.management import create_permissions
from django.db import migrations

PUBLISHER_PERMISSIONS = ["add_publisher", "change_publisher",
                         "delete_publisher"]


def _editor_permissions(apps):
    """The Editors group and the publisher permissions."""
    app_config = apps.get_app_config("news")
    app_config.models_module = True
    create_permissions(app_config, apps=apps, verbosity=0)
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    editors, _ = Group.objects.get_or_create(name="Editors")
    permissions = Permission.objects.filter(
        content_type__app_label="news", codename__in=PUBLISHER_PERMISSIONS
    )
    return editors, permissions


def grant(apps, schema_editor):
    """Give Editors the publisher permissions."""
    editors, permissions = _editor_permissions(apps)
    editors.permissions.add(*permissions)


def revoke(apps, schema_editor):
    """Undo: take them away again."""
    editors, permissions = _editor_permissions(apps)
    editors.permissions.remove(*permissions)


class Migration(migrations.Migration):

    dependencies = [
        ("news", "0002_create_groups"),
    ]

    operations = [
        migrations.RunPython(grant, revoke),
    ]
