# Configuration file for the Sphinx documentation builder.
#
# Builds Truth Reckoning's documentation from the docstrings in the news
# app. Run from this folder: make html (output in _build/html).
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import os
import sys

import django

# -- Django set-up -----------------------------------------------------------
# ".." is the folder holding manage.py, so Sphinx can import the project.
sys.path.insert(0, os.path.abspath(".."))
os.environ["DJANGO_SETTINGS_MODULE"] = "truth_reckoning.settings"

# settings.py requires these two values. Building the documentation never
# touches the database, so placeholders let the docs build even without a
# .env file. (Real values in .env or the environment are used if present.)
os.environ.setdefault("DJANGO_SECRET_KEY", "sphinx-documentation-build")
os.environ.setdefault("DB_PASSWORD", "not-used-by-sphinx")

django.setup()

# -- Project information -----------------------------------------------------

project = "Truth Reckoning"
copyright = "2026, Joshua Whitt"
author = "Joshua Whitt"
release = "1.0.0"

# -- General configuration ---------------------------------------------------

extensions = [
    "sphinx.ext.autodoc",    # build documentation from docstrings
    "sphinx.ext.viewcode",   # add links to the highlighted source code
    "sphinx.ext.napoleon",   # also read Google- and NumPy-style docstrings
]

# List class members in the order they appear in the code
autodoc_member_order = "bysource"

# Leave out class-level "queryset" attributes (the API views'): showing
# their value would run a database query, and the docs build shouldn't
# need a database.
autodoc_default_options = {"exclude-members": "queryset"}

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

language = "en"

# Django adds many attributes to every model (field accessors, related
# managers, DoesNotExist...). Their generic Django docstrings would bury the
# project's own documentation, so they are left out.
DJANGO_GENERATED = {"DoesNotExist", "MultipleObjectsReturned", "NotUpdated",
                    "objects"}


def skip_django_generated(app, what, name, obj, skip, options):
    """Leave Django-generated model attributes out of the documentation.

    :returns: True to skip the member, or None to let Sphinx decide
    :rtype: bool or None
    """
    if name in DJANGO_GENERATED:
        return True
    module = getattr(type(obj), "__module__", "") or ""
    if module.startswith("django.db.models"):
        return True
    return None


def setup(app):
    """Register the hook above with Sphinx."""
    app.connect("autodoc-skip-member", skip_django_generated)


# -- Options for HTML output -------------------------------------------------

html_theme = "sphinx_rtd_theme"
html_static_path = ["_static"]
