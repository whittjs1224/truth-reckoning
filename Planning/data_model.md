# Truth Reckoning: Data Model and Normalisation

This document designs the database tables and shows that they are
normalised to **third normal form (3NF)**, as the task requires before
implementation. Requirement IDs refer to `requirements.md`.

## 1. Diagram

![Data model](diagrams/data_model.pdf)

Crow's-foot notation: `||` one, `o|` zero or one, `o{` zero or many.
The junction tables (in the middle row) are the ones Django creates
automatically for each `ManyToManyField`.

## 2. Tables

Django names each table `<app>_<model>`, so in MariaDB they appear as
`news_user`, `news_article` and so on.

### 2.1 User (custom user model)

Replaces Django's built-in user (`AUTH_USER_MODEL = "news.User"`). It keeps
all of Django's normal user fields and adds:

| Column | Type | Notes |
|---|---|---|
| `role` | varchar(12) | `reader`, `journalist` or `editor`; required |
| `subscribed_publishers` | many-to-many → Publisher | **Reader only**; junction table `news_user_subscribed_publishers` |
| `subscribed_journalists` | many-to-many → User | **Reader only**; links a reader to journalists; junction table `news_user_subscribed_journalists` |

Journalist-only data is held in the other direction, by the rows that point
to the journalist: `Article.author` and `Newsletter.author`. Django gives
every user `user.articles` and `user.newsletters` (reverse relations) to read
them, which is how the task's "ForeignKey or reverse relation" option is
met.

The custom user must exist **before the first `migrate`**, because the rest
of Django's tables (sessions, admin log, tokens) link to it.

### 2.2 Publisher

| Column | Type | Notes |
|---|---|---|
| `id` | bigint | Primary key |
| `name` | varchar(120) | Unique |
| `description` | text | |
| `website` | varchar(200) | Optional URL |
| `created_at` | datetime | |
| `editors` | many-to-many → User | Junction `news_publisher_editors`; users with role Editor only |
| `journalists` | many-to-many → User | Junction `news_publisher_journalists`; users with role Journalist only |

### 2.3 Article

| Column | Type | Notes |
|---|---|---|
| `id` | bigint | Primary key |
| `title` | varchar(200) | |
| `content` | text | |
| `author_id` | FK → User | A journalist. `PROTECT`: a journalist with articles can't be deleted (deactivate instead) |
| `publisher_id` | FK → Publisher, nullable | **Null = independent article.** `PROTECT`: a publication with articles can't be deleted |
| `approved` | boolean | Default false |
| `approved_at` | datetime, nullable | When it was approved |
| `approved_by_id` | FK → User, nullable | The approving editor. `SET_NULL` if that editor is deleted |
| `created_at`, `updated_at` | datetime | |

Index on (`approved`, `created_at`), because nearly every page lists
"approved articles, newest first".

### 2.4 Newsletter

| Column | Type | Notes |
|---|---|---|
| `id` | bigint | Primary key |
| `title` | varchar(200) | |
| `description` | text | |
| `author_id` | FK → User | A journalist. `CASCADE`: their newsletters go with them |
| `articles` | many-to-many → Article | Junction `news_newsletter_articles`; approved articles only |
| `created_at`, `updated_at` | datetime | |

### 2.5 ApprovalLog

Rows written by the `/api/approved/` endpoint each time an article is
approved (FR-21, FR-22).

| Column | Type | Notes |
|---|---|---|
| `id` | bigint | Primary key |
| `article_id` | FK → Article, nullable | `SET_NULL`, so the log survives if the article is later deleted |
| `article_title` | varchar(200) | Title at the moment of approval (see section 4) |
| `approved_by_id` | FK → User, nullable | `SET_NULL` |
| `received_at` | datetime | When the endpoint received the POST |

### 2.6 Tables provided by Django and DRF

| Table | Holds |
|---|---|
| `auth_group`, `auth_permission`, `auth_group_permissions` | The three role groups and their permissions |
| `news_user_groups`, `news_user_user_permissions` | Which group each user is in |
| `authtoken_token` | One API token per user (DRF) |
| `django_session` | Logged-in sessions |

## 3. Normalisation

### 3.1 First normal form (1NF): one value per cell, no repeating groups

| Tempting design that breaks 1NF | What the model does instead |
|---|---|
| A `subscriptions` text column on the user: `"Fox Valley Gazette, Daily Ledger"` | A junction table with one row per subscription (`news_user_subscribed_publishers`) |
| Columns `article_1`, `article_2`, `article_3` … on the newsletter | A junction table with one row per newsletter–article pair (`news_newsletter_articles`) |
| An `editors` text column on the publisher | Junction tables `news_publisher_editors` and `news_publisher_journalists` |

Every column holds a single value, and every table has a primary key.

### 3.2 Second normal form (2NF): no column depends on only part of a key

2NF matters for tables whose key is made of several columns. Here, every
table has a single-column key (`id`), so no column can depend on "part" of
it. The junction tables hold nothing but their two foreign keys, so there is
nothing that could depend on just one of them. For example, a
subscription's publisher name is **not** copied into the junction table: it
is read from the Publisher row.

### 3.3 Third normal form (3NF): no column depends on another non-key column

| Tempting design that breaks 3NF | Why it's a problem | What the model does instead |
|---|---|---|
| `author_name` and `author_email` on Article | They depend on the author, not on the article; changing an email would mean updating every article | Only `author_id`; the name and email are read from the User row |
| `publisher_name` on Article | Depends on the publisher | Only `publisher_id` |
| `article_count` on Publisher or Newsletter | Depends on other rows, and goes out of date | Counted with a query when needed |
| A `group_name` column on the user | Duplicates what the group tables hold | Group membership is stored in Django's group tables only |

## 4. Deliberate exceptions, and how they stay correct

Three things look like duplication. Each has a reason, and the code keeps
them consistent:

| Item | Why it's kept | How it stays correct |
|---|---|---|
| **`role` and the group** | The task asks for both a role on the user **and** group membership based on it | The user's `save()` method sets the group from the role every time, so the two can't disagree |
| **`approved` and `approved_at`** | The task names an `approved` Boolean field; the date is needed for "when" | A database check constraint: `approved` is true **exactly when** `approved_at` is set. One `approve()` method sets both together |
| **`ApprovalLog.article_title`** | A log records what was approved at that moment; the article could later be edited or deleted | It's a historical snapshot, not a live copy, so it is meant to stay as it was |

## 5. Rules enforced by the data model

| Rule | Enforced by |
|---|---|
| Usernames and emails are unique | Unique columns |
| Publication names are unique | Unique column |
| `approved` ⇔ `approved_at` is set | Check constraint |
| An article's author is a journalist | Model validation (`clean`), forms and serializers |
| An article's publisher is one the author belongs to | Model validation, forms and serializers |
| Only readers have subscriptions; subscribed journalists are journalists | The user's `save()` clears subscriptions for other roles; the subscribe views check roles |
| Publication editors are editors; publication journalists are journalists | The publication form offers only users with those roles |
| A newsletter contains only approved articles | Form and serializer validation |
| Deleting never breaks history | `PROTECT` on article authors and publishers; `SET_NULL` on approvals and log entries |

Rules about **which role** a related user has can't be written as simple
database constraints, because they compare values in two different tables.
They are checked in the model's `clean()` method, which Django's forms and
the admin site call, and repeated in the API serializers, which don't call
`clean()`.

## 6. Key queries the design supports

| Need | Query (Django ORM) |
|---|---|
| Public article list | `Article.objects.filter(approved=True)` (uses the index) |
| A reader's feed and `GET /api/articles/subscribed/` | `Article.objects.filter(approved=True).filter(Q(publisher__in=user.subscribed_publishers.all()) \| Q(author__in=user.subscribed_journalists.all()))` |
| An editor's review queue | `Article.objects.filter(approved=False).filter(Q(publisher__editors=user) \| Q(publisher__isnull=True))` |
| Who to email on approval | Readers subscribed to the article's author, plus readers subscribed to its publisher, combined with `.distinct()` so nobody gets two emails |
