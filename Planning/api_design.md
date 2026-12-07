# Truth Reckoning: REST API and Approval Workflow Design

This document designs the REST API (task step 5), the approval signal
(task step 4) and the automated API tests (task step 6). Requirement IDs
refer to `requirements.md`; the access rules come from
`access_control_and_security.md`.

## 1. Purpose

The API lets third-party clients, such as a news-reader app or a partner
site, retrieve Truth Reckoning articles, including only the articles from
the publications and journalists a reader has subscribed to. Journalists
and editors can also manage articles through it, and the approval workflow
uses it to log every approved article.

## 2. Design principles

- **The task's paths, exactly**: `/api/articles/`, `/api/articles/subscribed/`,
  `/api/articles/{id}/`, `/api/token/` and `/api/approved/`.
- **Nouns in URLs, methods for actions**; one extra action URL,
  `/api/articles/{id}/approve/`, because approving isn't a plain update.
- **Token authentication** on everything except getting a token.
- **The server sets ownership and approval fields**: `author`, `approved`,
  `approved_by` and `approved_at` can't be sent by a client.
- **Standard status codes** (section 7) and DRF's standard error format.
- **JSON** for requests and responses; DRF's browsable pages in a browser.
- **Paginated lists**, 10 items per page.

## 3. Authentication

```
POST /api/token/
{"username": "maya", "password": "…"}

200 OK
{"token": "9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b"}
```

Every other request sends the token in a header:

```
Authorization: Token 9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b
```

| Situation | Response |
|---|---|
| No token | **401** `{"detail": "Authentication credentials were not provided."}` |
| Wrong or deleted token | **401** `{"detail": "Invalid token."}` |
| Wrong username or password at `/api/token/` | **400** `{"non_field_errors": ["Unable to log in with provided credentials."]}` |

Session authentication is also enabled, so DRF's browsable pages work for
someone logged in to the website.

## 4. Endpoints

Base URL: `http://127.0.0.1:8000/api/`

| # | Method | Endpoint | Does | Who |
|---|---|---|---|---|
| 1 | POST | `token/` | Exchange username and password for a token | Anyone with an account |
| 2 | GET | `articles/` | All **approved** articles, newest first. Optional filters `?publisher=ID`, `?journalist=ID` | Any role |
| 3 | GET | `articles/subscribed/` | Approved articles from the caller's subscribed publications **or** journalists | Readers |
| 4 | GET | `articles/{id}/` | One article: approved; or unapproved if it's the caller's own, or in an editor's scope | Any role |
| 5 | POST | `articles/` | Create an article; it starts unapproved and the caller is its author | Journalists |
| 6 | PUT, PATCH | `articles/{id}/` | Update an article. A journalist's edit of an approved article returns it to review | Its journalist; editors in scope |
| 7 | DELETE | `articles/{id}/` | Delete an article | Its journalist; editors in scope |
| 8 | POST | `articles/{id}/approve/` | Approve; fires the `article_approved` signal | Editors in scope |
| 9 | POST | `approved/` | Log an approved article (called by the signal receiver) | Editors |
| 10 | GET | `approved/` | List the approval log | Editors |
| 11 | GET | `newsletters/`, `newsletters/{id}/` | Newsletters and their articles | Any role |
| 12 | POST | `newsletters/` | Create a newsletter from approved articles | Journalists |
| 13 | PUT, PATCH, DELETE | `newsletters/{id}/` | Change or delete a newsletter | Its journalist; editors |
| 14 | GET | `publishers/`, `publishers/{id}/` | Publications, with their editors and journalists | Any role |
| 15 | GET | `users/me/` | The caller's own profile, including role-specific fields | Any role |

Endpoints 1 to 9 are the task's required set; 10 to 15 complete the API so
that every serializer the task names (Article, User, Newsletter, Publisher)
is used, and a client can discover publication and journalist IDs for its
filters.

## 5. Serializers and representations

Read-only fields appear in responses and are ignored if sent.

### 5.1 ArticleSerializer

| Field | Type | Notes |
|---|---|---|
| `id` | integer | Read-only |
| `title` | string | Required, up to 200 characters |
| `content` | string | Required |
| `author` | object | Read-only: `{"id": 4, "username": "maya"}`, set from the token |
| `publisher` | integer or null | Optional; null = independent. Must be a publication the author belongs to, else **400** |
| `publisher_name` | string or null | Read-only |
| `approved` | boolean | Read-only: changed only by the approve endpoint |
| `approved_at` | date-time or null | Read-only |
| `approved_by` | string or null | Read-only: the editor's username |
| `created_at`, `updated_at` | date-time | Read-only, ISO 8601 |

### 5.2 UserSerializer

Shows the "None" rule from `requirements.md` section 6: fields that don't
apply to the user's role are `null`.

| Field | Reader | Journalist | Editor |
|---|---|---|---|
| `id`, `username`, `role` | ✓ | ✓ | ✓ |
| `subscribed_publishers` | list of IDs | `null` | `null` |
| `subscribed_journalists` | list of IDs | `null` | `null` |
| `articles` (published independently) | `null` | list of IDs | `null` |
| `newsletters` | `null` | list of IDs | `null` |
| `publications` (member of) | `null` | list of IDs | list of IDs |

Email addresses are never included.

### 5.3 NewsletterSerializer

| Field | Type | Notes |
|---|---|---|
| `id` | integer | Read-only |
| `title`, `description` | string | Required |
| `author` | object | Read-only, set from the token |
| `articles` | list of integers | Article IDs; each must be **approved**, else **400** |
| `created_at`, `updated_at` | date-time | Read-only |

### 5.4 PublisherSerializer

| Field | Type | Notes |
|---|---|---|
| `id`, `name`, `description`, `website` | | Read-only through the API (editors manage publications on the website) |
| `editors`, `journalists` | lists of `{"id", "username"}` | Read-only |
| `article_count` | integer | Approved articles |

### 5.5 ApprovalLogSerializer

| Field | Type | Notes |
|---|---|---|
| `id` | integer | Read-only |
| `article` | integer | Required on POST; must exist and be approved |
| `article_title` | string | Read-only, copied at the time of logging |
| `approved_by` | string | Read-only, the caller (an editor) |
| `received_at` | date-time | Read-only |

### 5.6 Example: a journalist creates an article

```
POST /api/articles/
Authorization: Token …(maya's token)
{"title": "Library expands weekend hours",
 "content": "Starting in January…",
 "publisher": 2}
```

**201 Created**

```json
{
  "id": 31,
  "title": "Library expands weekend hours",
  "content": "Starting in January…",
  "author": {"id": 4, "username": "maya"},
  "publisher": 2,
  "publisher_name": "Fox Valley Gazette",
  "approved": false,
  "approved_at": null,
  "approved_by": null,
  "created_at": "2026-11-30T10:15:00-06:00",
  "updated_at": "2026-11-30T10:15:00-06:00"
}
```

### 5.7 Example: a reader's subscribed articles

```
GET /api/articles/subscribed/
Authorization: Token …(a reader's token)
```

**200 OK**

```json
{
  "count": 12,
  "next": "http://127.0.0.1:8000/api/articles/subscribed/?page=2",
  "previous": null,
  "results": [ {"id": 31, "title": "…", "approved": true, …}, … ]
}
```

## 6. The approval workflow (signal design)

The task's Option 1, with a **custom signal**. A custom signal fires only
at the moment of approval, whereas `post_save` would fire on every save of
every article, needing extra code to detect the change.

![Approval sequence diagram](diagrams/approval_sequence.pdf)


| Part | Where | Does |
|---|---|---|
| `article_approved = Signal()` | `news/signals.py` | The custom signal, sent with `article` and `approved_by` |
| `Article.approve(editor)` | `news/models.py` | Sets `approved`, `approved_at` and `approved_by` in one transaction, then `transaction.on_commit(…)` sends the signal |
| `email_subscribers` receiver | `news/signals.py` | Finds readers subscribed to the journalist **or** the publication (`.distinct()`), and sends **one email each** with `send_mass_mail` |
| `log_to_api` receiver | `news/signals.py` | `requests.post(f"{SITE_URL}/api/approved/", json={"article": id}, headers={"Authorization": "Token <editor's token>"}, timeout=5)` |
| Connecting the receivers | `news/apps.py` | `ready()` imports `signals.py`, so the `@receiver` decorators register at start-up |

Both the web view (`/review/<id>/approve/`) and the API endpoint
(`/api/articles/{id}/approve/`) call the same `approve()` method, so the
workflow is identical either way.

## 7. Status codes and errors

| Code | When |
|---|---|
| 200 OK | A successful GET, PUT or PATCH, and a successful approve |
| 201 Created | A new article, newsletter or log entry |
| 204 No Content | A successful DELETE |
| 400 Bad Request | Invalid data: a missing title, a publication the author doesn't belong to, an unapproved article in a newsletter, bad login details at `/api/token/` |
| 401 Unauthorized | No token, or an invalid one |
| 403 Forbidden | The wrong role, or an article outside the caller's scope |
| 404 Not Found | No such article, or an unapproved article the caller may not see |
| 405 Method Not Allowed | E.g. `DELETE /api/articles/` |
| 409 Conflict | Approving an article that is already approved |

Errors use DRF's standard shapes, `{"detail": "…"}` or
`{"field": ["…"]}`.

## 8. Implementation plan

| Piece | File |
|---|---|
| `rest_framework` and `rest_framework.authtoken` in `INSTALLED_APPS`; `REST_FRAMEWORK` settings: token and session authentication, `IsAuthenticated` by default, 10-item pages; `SITE_URL` in `.env` | `settings.py` |
| Serializers for Article, User, Newsletter, Publisher and ApprovalLog | `news/serializers.py` |
| Permission classes: `IsJournalist`, `IsReader`, `IsEditor`, `CanEditArticle` (own or scope), `CanApprove` | `news/api_permissions.py` |
| Views: a DRF `ModelViewSet` for articles with `subscribed` and `approve` actions; viewsets for newsletters and publishers; the approval log view; `users/me/` | `news/api_views.py` |
| URLs: a DRF router under `/api/`, plus `token/` (`obtain_auth_token`) | `news/api_urls.py` |
| The signal and its two receivers | `news/signals.py`, `news/apps.py` |

## 9. Testing plan (task step 6)

Tests use Django's test framework with DRF's `APITestCase`. **Email** is
checked through Django's test outbox (`mail.outbox`), and the **POST to
`/api/approved/`** is replaced with a mock (`unittest.mock.patch` on
`requests.post`), so no real network is used. `captureOnCommitCallbacks`
runs the after-commit signal inside each test.

| Task requirement | Tests (✓ success · ✗ refused) |
|---|---|
| Authenticated access per role | ✓ token from `/api/token/`; ✗ no token → 401; ✗ wrong password → 400; ✗ bad token → 401; each role reaches only its endpoints |
| Reader gets only subscribed content | ✓ articles from a followed journalist and a followed publication; ✗ unfollowed and unapproved articles absent; ✗ a journalist calling `subscribed/` → 403 |
| Journalist can create articles | ✓ 201, author = caller, `approved` false even if `true` is sent; ✗ reader → 403; ✗ editor → 403; ✗ a publication they don't belong to → 400 |
| Editor can approve and delete | ✓ approve → 200; ✓ delete → 204; ✗ out-of-scope approve → 403; ✗ journalist approving their own article → 403; ✗ approving twice → 409 |
| Update rules | ✓ journalist updates own article; ✓ the update of an approved article returns it to review; ✗ another journalist → 403 |
| Newsletters behave correctly | ✓ journalist creates one from approved articles; ✗ with an unapproved article → 400; ✓ editor edits it; ✗ reader edits → 403; ✓ everyone can read |
| Signal logic | ✓ approval emails each subscriber once (a reader following both journalist and publication gets one email); ✓ `requests.post` called once with the article ID, the editor's token and a timeout; ✓ a failing POST (mock raises `ConnectionError`) leaves the article approved; ✓ no emails or POST when an approval is refused |
| `/api/approved/` | ✓ editor posts → 201 log entry; ✗ reader → 403; ✗ unapproved article → 400 |
| The "None" rule | ✓ `users/me/` returns `null` reader fields for a journalist, and `null` journalist fields for a reader |

Postman screenshots of the main requests are a useful extra, kept in
`Planning/api_testing/`; the automated tests are the required evidence.

## 10. Traceability to the task

| Task requirement | Covered by |
|---|---|
| Step 4: signals: email subscribers | Section 6, `email_subscribers` |
| Step 4: signals: POST to `/api/approved/` with `requests` | Section 6, `log_to_api`; endpoint 9 |
| Step 5: `GET /api/articles/` | Endpoint 2 |
| Step 5: `GET /api/articles/subscribed/` | Endpoint 3 |
| Step 5: `GET /api/articles/{id}/` | Endpoint 4 |
| Step 5: `POST /api/articles/` (journalists only) | Endpoint 5 |
| Step 5: `PUT /api/articles/{id}/` (editors/journalists) | Endpoint 6 |
| Step 5: `DELETE /api/articles/{id}/` (editors/journalists) | Endpoint 7 |
| Step 5: token authentication and `/api/token/` | Section 3, endpoint 1 |
| Step 5: only journalists POST; only editors approve; readers only view | Section 4, `access_control_and_security.md` section 5 |
| Step 5: serializers for Article, User, Newsletter, Publisher | Section 5 |
| Step 6: automated tests, successes and failures, mocking | Section 9 |
