# Truth Reckoning: Django project

This folder holds the Django project (`manage.py`). Full setup steps, the
feature list and the API reference are in the
[main README](../README.md); the design is in [Planning](../Planning/).

## Everyday commands

Run these from this folder, with the virtual environment active
(`source ../venv/bin/activate`):

| Command | Does |
|---|---|
| `python manage.py migrate` | Builds the database, including the Readers, Journalists and Editors groups and their permissions |
| `python manage.py seed_demo` | Optional sample publications, users and articles (password `TruthDemo-2026!`) |
| `python manage.py runserver` | Runs the site at http://127.0.0.1:8000/ |
| `python manage.py test news` | Runs the 138 unit tests |

## Using the site

Every workflow is on the website; the admin site is only for oversight.

- **Register** at `/accounts/register/` as a Reader, Journalist or Editor.
- **Editors** create a publication at **Publications → + New
  publication**, and choose its editors and journalists. On the
  publication's page, its editors see **Edit details and staff** and
  **Delete**.
- **Journalists** write articles from **My dashboard**, for a publication
  they belong to or independently, and build newsletters.
- **Editors** approve articles from the **Review queue**. Approval emails
  each subscriber and logs the article at `/api/approved/`.
- **Readers** follow journalists and publications, and read **My feed**.

The REST API is at `/api/`; get a token at `/api/token/`.
