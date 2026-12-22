# Truth Reckoning

**Truth Reckoning** is a Django news application. Journalists write
articles, independently or for a publication; editors review and approve
them; and readers follow the publications and journalists they trust. When
an editor approves an article, a custom Django signal emails every
subscriber and logs the approval through the app's own REST API.

## Features

| Role | Can |
|---|---|
| **Visitor** | Browse and search approved articles, publications, journalists and newsletters; register as a reader, journalist or editor |
| **Reader** | Everything a visitor can, plus follow publications and journalists, see a personal feed, and receive an email when a followed source publishes |
| **Journalist** | Write, edit and delete their own articles (independent or for a publication they belong to); build newsletters from approved articles and email them to followers |
| **Editor** | Register on the site; create publications and choose their editors and journalists; review the queue of drafts for their publications (and independent articles), approve them, edit or delete them; edit newsletters; see the approval log |
| **Site operator** | Oversight in the Django admin site. No everyday task needs it: every role registers, and every publication is run, on the website |

- **Approval workflow with a custom signal**: `Article.approve()` saves the
  approval in a locked database transaction and, only once it has been
  committed, sends the `article_approved` signal. Its two receivers:
  - email each subscribed reader **once**, even if they follow both the
    journalist and the publication
  - `POST` the article to `/api/approved/` with the `requests` module,
    using the editor's API token. A failure is logged and the approval
    still stands
- **Roles, groups and permissions**: Readers, Journalists and Editors
  groups are created by data migrations, and registering puts each user in
  their role's group. A custom `approve_article` permission belongs to
  Editors only, so journalists can never approve their own work
- **Publications run by their editors**: an editor creates a publication
  (becoming its first editor), chooses its editors and journalists, and
  can delete it while it has no articles. Editors can only manage their
  own publications
- **Three layers of access checks** on every page and endpoint: logged in,
  the right role, and the right article (a journalist's own; an editor's
  publications)
- **A REST API** with token authentication, built with Django REST
  Framework: articles (including each reader's subscribed articles),
  approval, newsletters, publications and the caller's profile
- **The "None" rule**: role-specific data (a reader's subscriptions, a
  journalist's articles and newsletters) is `None` for users whose role it
  doesn't apply to, and readers' subscriptions are cleared if their role
  changes
- **Password reset by email**, with links that expire after 30 minutes
- **MariaDB** database in third normal form, a Bootstrap 5 front end, and
  **138 unit tests**
- **Runs in Docker** with one command (the app plus its MariaDB database),
  and **Sphinx documentation** generated from the code's docstrings

## Built with

Python 3.12+ · Django 6 · Django REST Framework · MariaDB (through
`mysqlclient`) · requests · python-dotenv · Bootstrap 5 · Sphinx ·
Docker and Docker Compose · flake8

## Project structure

```
truth-reckoning/
├── Dockerfile                The app's image
├── docker-compose.yml        Runs the app plus a MariaDB database
├── .dockerignore             Keeps secrets and local files out of the image
├── docker/mariadb-init.sql   Database set-up used by docker-compose.yml
├── Planning/                 Requirements, data model, UI layout, access
│                             control and security, API design, failure
│                             handling, diagrams and wireframes
├── README.md
├── requirements.txt
├── .flake8
├── .gitignore
└── truth_reckoning/          Django project (contains manage.py)
    ├── .env.example          Settings to copy into .env
    ├── docs/                 Sphinx documentation: conf.py, index.rst and
    │                         the built HTML in _build/html/
    ├── truth_reckoning/      Settings and top-level URLs
    ├── templates/            base.html, form field, 403 / 404 / 500 pages
    └── news/                 The app
        ├── models.py         User, Publisher, Article, Newsletter,
        │                     ApprovalLog
        ├── signals.py        article_approved and its two receivers
        ├── emails.py         Finding subscribers and sending email
        ├── permissions.py    Which articles and newsletters a user may
        │                     change (shared by the website and the API)
        ├── account_views.py  Register, log in/out, password reset
        ├── views.py          Reading, following, the reader's feed
        ├── journalist_views.py  Dashboard, articles, newsletters
        ├── editor_views.py   Review queue, approval, approval log
        ├── publisher_views.py  Creating and editing publications and
        │                     choosing their staff
        ├── serializers.py    API: how each model looks as JSON
        ├── api_views.py      API endpoints
        ├── api_permissions.py  API access rules
        ├── api_urls.py       API URLs (/api/)
        ├── management/commands/seed_demo.py  Sample data
        ├── forms.py, admin.py, context_processors.py, apps.py
        ├── migrations/       Including 0002_create_groups.py and
        │                     0003_editors_manage_publications.py
        ├── templates/        accounts/ and news/ pages, emails
        ├── static/           news/css/styles.css
        └── tests/            138 unit tests
```

## Setup

There are two ways to run Truth Reckoning: with **Docker** (quickest:
nothing to install but Docker) or in a **Python virtual environment**
with MariaDB installed on your computer.

Either way, start by getting the code:

```
git clone https://github.com/whittjs1224/truth-reckoning.git
cd truth-reckoning
```

## Option A: Run with Docker

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/)
(or Docker Engine with the Compose plugin). Start it, then from the
`truth-reckoning` folder:

```
docker compose up --build
```

The first build takes a few minutes. Docker Compose then starts two
containers:

- **db**: a MariaDB 11 database, with its data kept in a Docker volume
- **web**: the Django app, which waits for the database, builds the tables
  (`migrate`), loads the demo data (`seed_demo`) and starts the server

When the log shows `Starting development server at http://0.0.0.0:8000/`,
open **http://localhost:8000** and log in with one of the
[demo accounts](#with-the-demo-data). Emails, such as the ones sent when an
editor approves an article, are printed in the log.

| Command | Does |
|---|---|
| `docker compose up --build` | Build and start (Ctrl+C stops it) |
| `docker compose down` | Remove the containers (the database is kept) |
| `docker compose down -v` | Remove the containers **and** the database |
| `docker compose exec web python manage.py test news` | Run the tests inside the running container |
| `docker compose exec web python manage.py createsuperuser` | Create an admin account |

**No secrets are needed to try it:** `docker-compose.yml` has demo values
for the database password and the secret key. To use your own, create a
`.env` file in the `truth-reckoning` folder (next to
`docker-compose.yml`) with any of `DJANGO_SECRET_KEY`, `DB_PASSWORD`,
`DB_ROOT_PASSWORD`, `DJANGO_ALLOWED_HOSTS` and
`DJANGO_CSRF_TRUSTED_ORIGINS`. The demo set-up runs Django's development
server with `DEBUG` on: it is for trying the app, not for a live site.

**Opening it through another address** (for example a cloud shell's web
preview): logging in needs that address in `DJANGO_CSRF_TRUSTED_ORIGINS`.
Google Cloud Shell previews (`https://*.cloudshell.dev`) are already
included.

## Option B: Run in a virtual environment

These steps are for macOS with [Homebrew](https://brew.sh). On Linux or
Windows, install MariaDB and the MySQL client libraries the usual way for
your system.

### 1. Install MariaDB and create the database

```
brew install mariadb
brew services start mariadb
sudo mariadb
```

In the MariaDB prompt (choose your own password):

```sql
CREATE DATABASE truth_reckoning CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'truth_reckoning_user'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON truth_reckoning.* TO 'truth_reckoning_user'@'localhost';
GRANT ALL PRIVILEGES ON test_truth_reckoning.* TO 'truth_reckoning_user'@'localhost';
EXIT;
```

The last grant lets Django create its temporary test database.

### 2. Create a virtual environment and install the requirements

From the `truth-reckoning` folder:

```
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
brew install mysql-client pkg-config
export PKG_CONFIG_PATH="$(brew --prefix)/opt/mysql-client/lib/pkgconfig"
pip install -r requirements.txt
```

`mysql-client` and `pkg-config` are needed to build `mysqlclient`, the
package Django uses to talk to MariaDB.

### 3. Add your settings

```
cd truth_reckoning
cp .env.example .env
```

Edit `.env`: set `DB_PASSWORD` to the password from step 1, and
`DJANGO_SECRET_KEY` to a new key, which you can generate with:

```
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

`SITE_URL` must match the address the server runs on
(`http://127.0.0.1:8000` by default), because the approval signal posts to
`SITE_URL/api/approved/`. `.env` holds secrets and is never committed (it
is in `.gitignore`).

### 4. Build the database and run the site

```
python manage.py migrate
python manage.py seed_demo         # optional sample data
python manage.py runserver
```

- Site: http://127.0.0.1:8000/
- Admin site: http://127.0.0.1:8000/admin/
- API: http://127.0.0.1:8000/api/

`migrate` also creates the **Readers**, **Journalists** and **Editors**
groups and their permissions. A superuser (`python manage.py
createsuperuser`) is only needed if you want to look at the data in the
admin site.

## Trying it out

Everything below happens on the website; nothing needs the admin site.
A full checklist for every role, including the API in Postman, is in
[Planning/manual_testing.md](Planning/manual_testing.md).

### From scratch

1. **Register as an Editor.** You land on the Review queue, which explains
   that you don't edit any publications yet.
2. **Publications → + New publication.** Give it a name and description.
   You're always one of its editors; tick other editors and the journalists
   who write for it (register a journalist first, in a private window, to
   have one to tick).
3. **Register as a Journalist** (who you ticked in step 2). **+ New
   article** offers your publication, or Independent. Submit an article.
4. **Register as a Reader** and follow that journalist or publication.
5. **As the editor**, open the **Review queue**, review the article and
   click **Approve and publish**.
6. **In the Terminal** running the server: one email for each subscriber,
   and a line `"POST /api/approved/ HTTP/1.1" 201`, the signal logging the
   approval through the API. The **Approval log** lists it, and it appears
   in the reader's **My feed**.

Development prints emails in the Terminal; to send real email, set the
`EMAIL_*` values in `.env` (see `.env.example`). **Forgot password?** on
the login page prints its reset link in the Terminal too.

### With the demo data

`seed_demo` creates two publications, seven users and some articles and
drafts. Every demo user's password is `TruthDemo-2026!`.

| Username | Role |
|---|---|
| `ed_gazette` | Editor, Fox Valley Gazette |
| `ed_ledger` | Editor, Daily Ledger |
| `maya` | Journalist, Fox Valley Gazette |
| `sam` | Journalist, Daily Ledger |
| `riley` | Independent journalist |
| `ann` | Reader, follows maya |
| `ben` | Reader, follows the Fox Valley Gazette |

Log in as `maya` and write a Gazette article; as `ed_gazette`, approve it
(`ann` and `ben` are emailed). On the Gazette's page, `ed_gazette` sees
**Edit details and staff**: add `riley` as a journalist, and Riley can
then write for the Gazette.

## The REST API

Base URL: http://127.0.0.1:8000/api/. Get a token, then send it in an
`Authorization: Token <key>` header with every request. In a browser, the
website's login also works, and DRF shows each endpoint as a page.

| Method | Endpoint | Who |
|---|---|---|
| POST | `token/` | Anyone with an account (send `username` and `password`) |
| GET | `articles/` | All roles: approved articles; filter with `?publisher=ID` or `?journalist=ID` |
| GET | `articles/subscribed/` | Readers: approved articles from what they follow |
| GET | `articles/{id}/` | All roles (drafts: their journalist and editors in scope) |
| POST | `articles/` | Journalists |
| PUT, PATCH, DELETE | `articles/{id}/` | The article's journalist; editors in scope |
| POST | `articles/{id}/approve/` | Editors in scope (409 if already approved) |
| GET, POST | `approved/` | Editors (the approval log; written by the signal) |
| GET, POST | `newsletters/` | Read: all roles; create: journalists |
| GET, PUT, PATCH, DELETE | `newsletters/{id}/` | Read: all; change: its journalist and editors |
| GET | `publishers/`, `publishers/{id}/` | All roles |
| GET | `users/me/` | All roles: own profile; fields that don't apply to the role are `null` |

Responses: 401 without a valid token, 403 for the wrong role or an article
outside the caller's scope, 400 for invalid data, 404 for an article the
caller may not see. The full design is in
[Planning/api_design.md](Planning/api_design.md).

Example with `curl`:

```
curl -X POST http://127.0.0.1:8000/api/token/ \
     -d 'username=maya' -d 'password=TruthDemo-2026!'
curl http://127.0.0.1:8000/api/articles/ \
     -H "Authorization: Token <the token from above>"
```

## Running the tests

From the folder with `manage.py`:

```
python manage.py test news
```

The 138 tests cover the models and role rules, registration and login,
reading and following, journalists' and editors' pages, publication
management, the approval signal,
every API endpoint with each role (successes and refusals), and the demo
data command. Emails go to Django's test outbox and the signal's `requests`
call is replaced with a mock, so the tests need no network.

| File | Tests |
|---|---|
| `test_models.py` | Roles and groups, the "None" rule, article rules |
| `test_accounts.py` | Registration for every role, login, logout, password reset |
| `test_reading.py` | Browsing, visibility of drafts, following, the feed |
| `test_journalist.py` | Articles and newsletters on the website |
| `test_publishers.py` | Creating and editing publications, choosing staff, deleting |
| `test_approval.py` | Review queue, approval, the signal, `/api/approved/` |
| `test_api.py` | Tokens, articles, subscriptions, approval, newsletters, publications, profiles |
| `test_seed.py` | The `seed_demo` command |

Code style is checked with flake8 (PEP 8, settings in `.flake8`), from the
`truth-reckoning` folder:

```
flake8
```

## Documentation

Developer documentation, generated with [Sphinx](https://www.sphinx-doc.org/)
from the docstrings in the `news` app, is in `truth_reckoning/docs`. Open
**`truth_reckoning/docs/_build/html/index.html`** in a browser: it explains
how each role uses the site and documents every module, class and
function, with links to the source code.

To rebuild it after changing docstrings (virtual environment active):

```
cd truth_reckoning/docs
make clean
make html
```

If a module is added, regenerate the module pages first, from the
`truth_reckoning` folder: `sphinx-apidoc -e -f -o docs news news/migrations
news/tests`.

## Planning

The [Planning](Planning/) folder holds the design, written before the
code: [requirements](Planning/requirements.md),
[data model](Planning/data_model.md) (normalised to third normal form),
[UI layout](Planning/ui_layout.md) with wireframes,
[access control and security](Planning/access_control_and_security.md),
[API design](Planning/api_design.md) and
[failure handling](Planning/failure_handling.md), with diagrams of the
data model, the site map and the approval sequence.
