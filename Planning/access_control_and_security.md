# Truth Reckoning: Access Control and Data Security

This document plans who can do what, how each rule is enforced on the
website and in the API, and how accounts, tokens and data are protected.
Requirement IDs refer to `requirements.md`.

## 1. Roles and groups

| Role (`user.role`) | Group | Set by |
|---|---|---|
| `reader` | **Readers** | Registration |
| `journalist` | **Journalists** | Registration |
| `editor` | **Editors** | Registration |
| — (superuser) | none needed | `createsuperuser` |

The custom user model's `save()` method puts each user in the group named
after their role and removes them from the other two, so role and group can
never disagree (FR-7). Users choose their role when they register and
can't change it afterwards; only the site operator can, in the admin site.

An editor's powers are limited to **their own publications** (plus
independent articles), so registering as an editor gives no access to
anyone else's publication. A publication's existing editors decide who else
edits it.

## 2. Group permissions

Django creates add, change, delete and view permissions for every model.
One extra, custom permission is defined on Article: **`approve_article`**
("Can approve articles"), because approval is a separate power from
editing.

| Permission | Readers | Journalists | Editors |
|---|:---:|:---:|:---:|
| `view_article` | ✓ | ✓ | ✓ |
| `add_article` | — | ✓ | — |
| `change_article` | — | ✓ | ✓ |
| `delete_article` | — | ✓ | ✓ |
| `approve_article` (custom) | — | — | ✓ |
| `view_newsletter` | ✓ | ✓ | ✓ |
| `add_newsletter` | — | ✓ | — |
| `change_newsletter` | — | ✓ | ✓ |
| `delete_newsletter` | — | ✓ | ✓ |
| `view_publisher` | ✓ | ✓ | ✓ |
| `add_publisher` | — | — | ✓ |
| `change_publisher` | — | — | ✓ |
| `delete_publisher` | — | — | ✓ |

The article and newsletter rows are exactly the task's lists: readers
view; editors view, update and delete; journalists create, view, update
and delete. The publisher rows let editors run publications on the
website (added by migration 0003). As in
shop_local, a **data migration** creates the groups and assigns these
permissions, so they exist on any fresh database after `migrate`.

## 3. Three layers of checks

Permissions say what **kind** of thing a user may do; they can't say
**which** articles. Every page and endpoint that changes data checks three
things:

| Layer | Question | Website | API | Fails with |
|---|---|---|---|---|
| 1. Authentication | Who is this? | `@login_required` | Token authentication + `IsAuthenticated` | Website: log-in page · API: **401** |
| 2. Role | Is this the right kind of user? | `@permission_required("news.change_article", raise_exception=True)` | Custom permission classes checking the same Django permissions | **403** |
| 3. Scope | Is it theirs, or in their care? | Look-ups filtered by scope (below) | The same scope rules in object permissions | Website: **404** · API: **403** |

### Scope rules

| Who | May change or delete | Expressed as |
|---|---|---|
| A journalist | Their **own** articles and newsletters | `author=request.user` |
| An editor | Articles of the publications they edit, **plus independent articles** | `Q(publisher__editors=user) \| Q(publisher__isnull=True)` |
| An editor | Any newsletter | (no extra filter: FR-29) |
| An editor | The publications they are an editor of: details, staff, deletion | `Publisher.objects.filter(editors=user)` |

On the website, an article outside the user's scope simply isn't found
(404), which reveals nothing. In the API, approved articles are readable by
everyone anyway, so a clear 403 is more useful to the developer calling it.

## 4. Access matrix: website

✓ allowed · — not allowed · "own" only their own · "scope" only articles
in their care (section 3) · → login: sent to log in first

| Page or action | Visitor | Reader | Journalist | Editor |
|---|:---:|:---:|:---:|:---:|
| Read approved articles, publications, journalists, newsletters | ✓ | ✓ | ✓ | ✓ |
| Read an **unapproved** article | — (404) | — (404) | own | scope |
| Register / log in / reset password | ✓ | — | — | — |
| Follow or unfollow; My feed; Subscriptions | → login | ✓ | — (403) | — (403) |
| My dashboard | → login | — (403) | ✓ | — (403) |
| Create an article or newsletter | → login | — (403) | ✓ | — (403) |
| Edit or delete an article | → login | — (403) | own | scope |
| Edit or delete a newsletter | → login | — (403) | own | ✓ |
| Send a newsletter to subscribers | → login | — (403) | own | — (403) |
| Review queue, review page, **approve** | → login | — (403) | — (403) | scope |
| Approval log | → login | — (403) | — (403) | ✓ |
| Create a publication | → login | — (403) | — (403) | ✓ |
| Edit a publication, choose its staff, delete it (no articles) | → login | — (403) | — (403) | own (404 otherwise) |
| Admin site | — | — | — | — (site operator only) |

**Journalists can't approve their own work.** Only the Editors group has
`approve_article`, and journalists aren't editors, so no article can skip
review.

**Hiding buttons isn't security.** Templates hide what a user can't use,
but every view checks the rules itself, because anyone can type a URL.

## 5. Access matrix: API

| Endpoint | No token | Reader | Journalist | Editor |
|---|:---:|:---:|:---:|:---:|
| `POST /api/token/` | ✓ (with username and password) | ✓ | ✓ | ✓ |
| `GET /api/articles/`, `GET /api/articles/{id}/` (approved) | 401 | ✓ | ✓ | ✓ |
| `GET /api/articles/subscribed/` | 401 | ✓ | 403 | 403 |
| `POST /api/articles/` | 401 | 403 | ✓ (author = caller) | 403 |
| `PUT /api/articles/{id}/` | 401 | 403 | own | scope |
| `DELETE /api/articles/{id}/` | 401 | 403 | own | scope |
| `POST /api/articles/{id}/approve/` | 401 | 403 | 403 | scope |
| `POST /api/approved/` | 401 | 403 | 403 | ✓ (editor's token) |
| `GET /api/approved/` | 401 | 403 | 403 | ✓ |
| Newsletter and publisher reads | 401 | ✓ | ✓ | ✓ |

The details, including the request and response formats, are in
`api_design.md`.

## 6. Passwords and password reset

| Measure | How |
|---|---|
| Passwords never stored as text | Django's PBKDF2-SHA256 hashing with a salt |
| Strong passwords | Django's four password validators |
| No hints on failed logins | "Invalid username or password" |
| Reset links | Django's built-in password-reset views. The link carries a signed token (an HMAC based on the secret key, the user's current password hash and last login), so **nothing is stored in the database**; it expires after 30 minutes (`PASSWORD_RESET_TIMEOUT`) and stops working once the password changes, which makes it single-use. The page shows the same message whether or not the email exists |

## 7. API tokens

| Measure | Why |
|---|---|
| DRF token authentication: `POST /api/token/` with username and password returns a token; requests send `Authorization: Token <key>` | The password is sent once, not with every request (unlike Basic authentication) |
| Tokens are random 40-character keys | Unguessable |
| A token works only for its user's role and scope | The token identifies the user; the same three layers of checks apply |
| The admin can delete a token in the admin site; the next `POST /api/token/` issues a new one | Revoking a lost or leaked token |
| HTTPS required outside development | DRF stores and sends tokens as plain text, so they must travel encrypted; noted in the README |

## 8. The approval workflow

| Risk | Protection |
|---|---|
| Someone forges an approval | Approving needs `approve_article` **and** the article in the editor's scope, on both the website and the API |
| A journalist edits an article after approval | Any edit by its journalist sets `approved` back to false, so it returns to the queue |
| Anyone writes fake entries in the approval log | `POST /api/approved/` needs an editor's token. The signal receiver sends the approving editor's own token |
| The receiver's request is redirected elsewhere | The address it posts to comes from settings (`SITE_URL`), never from user input |
| Readers see each other's email addresses | Each subscriber gets their **own** email (not one email with everyone in "To" or "CC") |
| Emails go out for an approval that was rolled back | The receiver runs only after the database transaction commits (`transaction.on_commit`) |
| A slow or failing email server or API call blocks the editor | A 5-second timeout on the POST; failures are caught and logged, and the approval stands |

## 9. Forms, input and output

| Threat | Protection |
|---|---|
| Cross-site request forgery | `{% csrf_token %}` on every form; changes by POST only (`@require_POST`) |
| SQL injection | The ORM only; no raw SQL |
| Cross-site scripting in article text | Article content is plain text, shown with Django's auto-escaping and the `linebreaks` filter; `|safe` is never used on user content |
| Bad or malicious input | ModelForms and serializers validate every field: required titles, publication membership, approved-only newsletter articles, roles of related users |
| Mass assignment through the API | `author`, `approved`, `approved_by` and `approved_at` are read-only in the serializers; the server sets them |
| Clickjacking | Django's `XFrameOptionsMiddleware` |

## 10. Secrets, database and admin

- `SECRET_KEY`, the database password and the email password are read from
  `.env` (never committed); `.env.example` lists the names.
- `DEBUG` comes from `.env`; it is `False` anywhere public, so error pages
  show no code or settings.
- The app uses its own MariaDB user, `truth_reckoning_user`, with rights
  only on its own database (and the test database).
- Only superusers can use `/admin/`; editors, journalists and readers never
  get `is_staff`.

## 11. Security tests

Automated tests check the rules, including that the wrong user is
refused:

- Each role sees only its own navigation and pages; the wrong role gets 403.
- A journalist can't edit or delete another journalist's article (404 on the
  website, 403 in the API), and nothing changes.
- An editor can't approve an article from a publication they don't edit.
- A journalist can't approve anything, including their own article.
- Editing an approved article as its journalist sends it back for review.
- A reader's subscribed feed (web and API) contains only their sources.
- API requests without a token get 401; with a reader's token, `POST
  /api/articles/` gets 403.
- `POST /api/approved/` without an editor's token gets 401 or 403.
- Approval emails each subscriber once, in separate messages, and posts to
  `/api/approved/` once (both mocked); a failed POST leaves the approval
  in place.
