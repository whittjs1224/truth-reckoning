Truth Reckoning documentation
=============================

**Truth Reckoning** is a Django news application. Journalists write
articles, independently or for a publication; editors review and approve
them; and readers follow the publications and journalists they trust.
When an editor approves an article, a custom signal emails every
subscriber and logs the approval through the app's REST API.

Using the site
--------------

* **Readers** register, follow publications and journalists, and read
  approved articles in **My feed**. They are emailed when something they
  follow is published.
* **Journalists** write articles from **My dashboard**, for a publication
  they belong to or independently, and build and send newsletters.
* **Editors** create publications and choose their staff, review the
  **Review queue**, and approve articles. Each approval appears in the
  **Approval log**.
* The **REST API** is at ``/api/``. Get a token from ``/api/token/`` and
  send it as ``Authorization: Token <key>``.

How the code is organised
-------------------------

The project's code is in the ``news`` app. The pages below are built from
the docstrings in its modules:

* :mod:`news.models`: the data: users and their roles, publications,
  articles, newsletters and the approval log
* :mod:`news.permissions` and :mod:`news.api_permissions`: who may change
  what
* :mod:`news.signals` and :mod:`news.emails`: the approval signal and the
  emails it sends
* the views (website pages) and the API views, serializers and URLs

Setup instructions are in the project's ``README.md``.

.. toctree::
   :maxdepth: 2
   :caption: Contents:

   modules
