# Truth Reckoning: Requirements

## 1. Overview

**Truth Reckoning** is a Django news application. Independent journalists
write articles, either on their own or for publications they belong to.
Every article is checked by an editor before anyone can read it. Readers
follow the publications and journalists they trust: when an editor approves
an article, its subscribers receive it by email, and the approval is logged
through the application's own REST API. Journalists also put together
newsletters: curated collections of approved articles.

| | |
|---|---|
| Django project | `truth_reckoning` |
| Django app | `news` |
| Database | MariaDB |
| Front end | Django templates and Bootstrap 5 |
| API | Django REST Framework with token authentication |
| Approval actions | A custom Django signal, `article_approved` |

---

## 2. Users and roles

Every account has exactly one **role**, stored on the custom user model.
Saving a user puts them in the Django **group** with the same name, and the
group carries that role's permissions (section 4.2).

| Role | Who they are | How they get the role |
|---|---|---|
| **Visitor** | Anyone not logged in | Default |
| **Reader** | Someone who follows the news | Registers and chooses "Reader" |
| **Journalist** | A writer, independent or affiliated with publications | Registers and chooses "Journalist" |
| **Editor** | Runs publications: creates them, chooses their staff, and checks and approves their articles | Registers and chooses "Editor" |
| **Admin** | The site operator | Created with `createsuperuser` |

**Why editors can sign themselves up, safely:** an editor's power is
limited to their own publications. A new editor's review queue holds only
independent articles until they create a publication, or an existing
publication's editors add them to its staff. Journalists still can't
approve anything, so no article skips review.

**Roles and groups are different things.** The role is a field on the user
that says what they are; the group is a set of permissions. The app keeps
them in step automatically whenever a user is saved, including at
registration.

---

## 3. User stories

### Visitor
- **V1.** As a visitor, I want to read approved articles and newsletters, so
  I can judge the site before signing up.
- **V2.** As a visitor, I want to register as a reader or a journalist.

### Reader
- **R1.** As a reader, I want to subscribe to and unsubscribe from
  publications and individual journalists.
- **R2.** As a reader, I want an email when an article from a publication
  or journalist I follow is approved.
- **R3.** As a reader, I want a "My feed" page showing only articles from my
  subscriptions.
- **R4.** As a reader, I want to receive the newsletters of journalists I
  follow.
- **R5.** As a reader, I want to fetch articles through the API, including
  only my subscribed articles, using a token.

### Journalist
- **J1.** As a journalist, I want to write an article, either independently
  or for a publication I belong to.
- **J2.** As a journalist, I want to see my articles and whether each is
  waiting for review or approved.
- **J3.** As a journalist, I want to edit and delete my own articles.
- **J4.** As a journalist, I want to create, edit and delete newsletters
  made from approved articles, and send a newsletter to my subscribers.
- **J5.** As a journalist, I want to create articles through the API.

### Editor
- **E1.** As an editor, I want a review queue of articles waiting for my
  approval.
- **E2.** As an editor, I want to read, edit, approve or delete an article
  in my queue.
- **E3.** As an editor, I want approval to email subscribers and log the
  article automatically.
- **E4.** As an editor, I want to edit and delete newsletters.
- **E5.** As an editor, I want to approve, update and delete articles
  through the API.
- **E6.** As an editor, I want to register myself and create a publication
  on the website, becoming its first editor.
- **E7.** As an editor, I want to choose my publication's editors and
  journalists, change its details, and delete it if it has no articles.

### Admin
- **A1.** As the admin, I want to oversee all data in the admin site; no
  everyday task should need it.

---

## 4. Functional requirements

Priority: **M** = must have (required by the task), **S** = should have,
**C** = could have.

### 4.1 Accounts

| ID | Requirement | Priority |
|---|---|---|
| FR-1 | Visitors can register with a username, a unique email address, a password entered twice, and a role: **Reader**, **Journalist** or **Editor**. Registration puts the user in their role's group, giving them its permissions. | M |
| FR-2 | Passwords must pass Django's password validators. | M |
| FR-3 | Users can log in and log out (logout by POST only). A failed login gives a general message. | M |
| FR-4 | Users can reset a forgotten password by email, through a link that expires and works once. | S |
| FR-5 | The navigation bar shows the links for the user's role. | M |

### 4.2 Roles, groups and permissions

| ID | Requirement | Priority |
|---|---|---|
| FR-6 | The custom user model has a `role` field: `reader`, `journalist` or `editor`. | M |
| FR-7 | Saving a user puts them in the group matching their role and removes them from the other role groups. | M |
| FR-8 | The three groups, and their permissions, are created automatically by a data migration: | M |
| | **Readers**: view articles, view newsletters | |
| | **Editors**: view, change and delete articles and newsletters, plus the custom permission **approve articles**, plus add, change and delete publications (migration 0003) | |
| | **Journalists**: add, view, change and delete articles and newsletters | |
| FR-9 | Reader-only fields (subscriptions) are emptied for users who aren't readers; journalist-only data (independently published articles and newsletters) can only belong to journalists. See section 6. | M |

### 4.3 Publications

| ID | Requirement | Priority |
|---|---|---|
| FR-10 | Editors create publications on the website, each with a unique name, a description and an optional website. The creator becomes one of its editors. | M |
| FR-11 | A publication can have many editors and many journalists, and a user can belong to many publications. | M |
| FR-12 | Everyone can see a list of publications and each publication's page, with its approved articles, its editors and its journalists. | M |
| FR-12a | A publication's editors can change its details and choose its staff: editors (users with the Editor role; at least one) and journalists (users with the Journalist role). Other editors can't (404). | M |
| FR-12b | A publication's editors can delete it while it has no articles; with articles, deletion is refused so no article loses its publication. | S |

### 4.4 Articles

| ID | Requirement | Priority |
|---|---|---|
| FR-13 | An article has a title, content, an author (a journalist), a created date, an updated date, an `approved` flag, and an optional publisher. | M |
| FR-14 | **No publisher means an independent article.** A journalist can only choose a publisher they belong to. | M |
| FR-15 | New articles start **not approved**; only approved articles are visible to visitors and readers. | M |
| FR-16 | Journalists can create, view, edit and delete **their own** articles. Editing an approved article sends it back for review. | M |
| FR-17 | Article pages show the title, author, publisher (or "Independent"), date and content. | M |
| FR-18 | Articles can be searched by title. | C |

### 4.5 Review and approval

| ID | Requirement | Priority |
|---|---|---|
| FR-19 | Editors have a **review queue** of unapproved articles they are responsible for: articles of the publications they edit, plus independent articles. | M |
| FR-20 | Editors can open, edit, **approve** or delete an article in their queue. Approving records who approved it and when. | M |
| FR-21 | Approval sends the custom signal `article_approved`. Its receiver: | M |
| | (a) emails the article to every reader subscribed to its **journalist** or its **publisher**, once per reader even if they follow both; | |
| | (b) sends a **POST** request to the app's own API endpoint `/api/approved/`, using Python's `requests` module, to log the approval. | |
| FR-22 | `/api/approved/` stores a log entry (the article, who approved it, when) that editors can list. | M |
| FR-23 | The emails and the POST happen only after the approval is saved, and a failure in either is logged and doesn't undo the approval. | M |

### 4.6 Subscriptions

| ID | Requirement | Priority |
|---|---|---|
| FR-24 | Readers can subscribe to and unsubscribe from publications and journalists, from the publication and journalist pages. | M |
| FR-25 | Readers have a **My feed** page listing approved articles from their subscriptions, newest first. | M |
| FR-26 | Readers have a page listing their subscriptions. | S |

### 4.7 Newsletters

| ID | Requirement | Priority |
|---|---|---|
| FR-27 | A newsletter has a title, a description, a created date, an author (a journalist) and a set of articles. | M |
| FR-28 | Journalists can create, edit and delete their own newsletters, choosing from **approved** articles. | M |
| FR-29 | Editors can edit and delete any newsletter. | M |
| FR-30 | Everyone can view newsletters. | M |
| FR-31 | A newsletter's author can send it by email to the readers subscribed to them. | S |

### 4.8 REST API

| ID | Requirement | Priority |
|---|---|---|
| FR-32 | `POST /api/token/` exchanges a username and password for a token; all other endpoints need `Authorization: Token …`. | M |
| FR-33 | `GET /api/articles/`: all approved articles. | M |
| FR-34 | `GET /api/articles/subscribed/`: approved articles from the caller's subscribed publications and journalists (readers). | M |
| FR-35 | `GET /api/articles/{id}/`: one article. | M |
| FR-36 | `POST /api/articles/`: create an article (**journalists only**). | M |
| FR-37 | `PUT` and `DELETE /api/articles/{id}/`: update or delete an article (**editors and the article's journalist**). | M |
| FR-38 | `POST /api/articles/{id}/approve/`: approve an article (**editors only**). | M |
| FR-39 | `POST /api/approved/` logs an approval; `GET /api/approved/` lists the log (editors). | M |
| FR-40 | Read endpoints for newsletters and publications. | M |
| FR-41 | DRF serializers for Article, User, Newsletter and Publisher. | M |

Full details are in `api_design.md`.

### 4.9 Administration

| ID | Requirement | Priority |
|---|---|---|
| FR-42 | Every model is registered in the admin site for the site operator's oversight. Every user workflow (registering any role, managing publications and staff) is available on the website, so none depends on the admin site. | M |

---

## 5. Data the system stores

| Entity | Main fields | Links |
|---|---|---|
| **User** (custom) | username, email, password (hashed), role | Reader: subscribes to many publications and many journalists |
| **Publisher** | name, description, website, created_at | Many editors and many journalists (both Users) |
| **Article** | title, content, created_at, updated_at, approved, approved_at | Author: one journalist; publisher: one or none; approved_by: one editor or none |
| **Newsletter** | title, description, created_at, updated_at | Author: one journalist; many articles |
| **ApprovalLog** | received_at, article title (copied) | The article (kept if deleted: null), the approving editor |
| **Token** (from DRF) | key | One per user |

Tables are normalised to third normal form; the reasoning and diagram are
in `data_model.md`.

---

## 6. Interpreting the "None" requirement

The task says that when a user is a journalist, the reader fields should be
`None`, and vice versa. Many-to-many fields (the subscriptions) can't hold
`None`; the equivalent is an **empty** set. So:

- **When a user's role is not Reader**, their publication and journalist
  subscriptions are cleared, and any code reading them gets an empty
  result. The app's helper methods return `None` for non-readers, so
  "this user has no reader data" is explicit.
- **Journalist data** (articles and newsletters published independently) is
  stored on the Article and Newsletter tables, pointing to the author. It
  can only point to a journalist: the forms, serializers and model
  validation all refuse any other role, so readers and editors always have
  none. The helper methods return `None` for non-journalists.

---

## 7. Non-functional requirements

| ID | Area | Requirement |
|---|---|---|
| NFR-1 | Security | Passwords hashed by Django; reset tokens stored only as hashes. |
| NFR-2 | Security | Every page and API endpoint checks login, role and, where relevant, ownership or publication membership. |
| NFR-3 | Security | CSRF protection on every form; changes only by POST. |
| NFR-4 | Security | Secrets (secret key, database and email passwords) in a `.env` file that is never committed. |
| NFR-5 | Data | MariaDB, with the whole schema and the groups created by `migrate`. Tables normalised to 3NF. |
| NFR-6 | Reliability | Approval is saved first; emails and the API post run after the save is committed, and their failures are logged, not shown as errors. |
| NFR-7 | Reliability | The self-POST to `/api/approved/` has a timeout, so approval never hangs. |
| NFR-8 | Usability | Bootstrap 5, works on phones and desktops, clear messages after every action. |
| NFR-9 | Accessibility | Labels on every field, text not color alone, WCAG AA contrast. |
| NFR-10 | Code quality | PEP 8 (flake8 clean), docstrings and comments, small functions, defensive input checks and exception handling. |
| NFR-11 | Testing | Automated tests for every role, subscriptions, newsletters, the web pages, the API and the approval signal (with email and the POST mocked). |
| NFR-12 | Portability | `requirements.txt`, `.env.example` and a README let anyone set the project up. |

---

## 8. Out of scope

- Comments on articles
- Paid subscriptions or paywalls
- Images and media uploads in articles
- Article rejection notes (editors edit, approve or delete)
- Scheduled publishing
- Real external services: the "external" share is simulated by the app's
  own `/api/approved/` endpoint, as the task specifies

---

## 9. Assumptions

- Approved articles are public, as on a typical news site. The Reader role
  adds subscriptions, the feed, emails and API access.
- Independent articles can be reviewed by any editor; publication articles
  only by that publication's editors.
- In development, emails are printed in the Terminal (console back end).
- The development server handles the app's request to its own
  `/api/approved/` endpoint (Django's `runserver` serves requests in
  parallel threads).

---

## 10. Traceability to the task

| Task step | Covered by |
|---|---|
| Design first: functional and non-functional requirements | Sections 4 and 7 |
| Plan the UI/UX | `ui_layout.md` |
| Normalise the tables | Section 5, `data_model.md` |
| 1–2. Project and app | Section 1 |
| 3. Article model | FR-13 to FR-17 |
| 3. Publisher model | FR-10 to FR-12b |
| 3. Newsletter model | FR-27 to FR-31 |
| 3. Custom user, roles, groups, permissions | FR-6 to FR-9, section 6 |
| 4. Editors review and approve; access control | FR-19 to FR-20, NFR-2 |
| 4. Signals: email subscribers, POST to `/api/approved/` | FR-21 to FR-23 |
| 5. REST API endpoints | FR-33 to FR-41 |
| 5. Token authentication and `/api/token/` | FR-32 |
| 5. Authorisation by role | FR-36 to FR-39 |
| 6. Automated API tests | NFR-11, `api_design.md` |
| MariaDB | NFR-5 |
