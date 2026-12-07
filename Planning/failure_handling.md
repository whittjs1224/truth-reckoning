# Truth Reckoning: Failure Handling and Defensive Coding

The task asks for defensive coding: validating user input, and handling
errors with exceptions. This document plans what Truth Reckoning does when
something goes wrong, and how it recovers. Requirement IDs refer to
`requirements.md`.

## 1. Principles

1. **An approval, once saved, stands.** Emails and the API log are extras
   that happen after it; their failure is reported and logged, never
   allowed to undo it.
2. **Validate at every door.** The same rules are checked in the web forms,
   the API serializers and the model, because each is a separate way in.
3. **Tell the user plainly; tell the developer everything.** Users see a
   short message; the full error goes to the log file.
4. **Catch specific exceptions.** Each `except` names what it expects
   (`requests.RequestException`, `SMTPException`, `Article.DoesNotExist`),
   never a bare `except:`, so real bugs aren't hidden.
5. **Never reveal private information in errors**: no email addresses, no
   hints about which usernames exist, no code or settings.

## 2. Input mistakes

| Situation | Caught by | The user sees |
|---|---|---|
| Missing title or content | Form / serializer required fields | The form again with "This field is required" (web) or **400** with the field named (API) |
| A publication the journalist doesn't belong to | Form choices, serializer `validate_publisher`, model `clean()` | "Choose a publication you write for" / **400** |
| An unapproved article added to a newsletter | Form choices, serializer `validate_articles` | "Only approved articles can be added" / **400** |
| An editor or reader set as an article's author (admin site) | Model `clean()` | "The author must be a journalist" |
| A role chosen at registration other than Reader or Journalist (e.g. a tampered form) | Form choice field | "Select a valid choice" |
| Duplicate username or email | Unique checks in the registration form | The specific message |
| Weak or mismatched passwords | Django's validators | The specific rule that failed |
| An ID in a URL that isn't a number | URL converter `<int:id>` | **404** |

## 3. Access problems

| Situation | Result |
|---|---|
| Not logged in on a protected page | Sent to log in, then back |
| No or bad API token | **401** with DRF's message |
| Wrong role | **403** page or JSON |
| Out of scope (another journalist's article; another publication's article for an editor) | **404** on the website, **403** in the API |
| Approving an already-approved article | Web: an information message; API: **409** |
| A form left open until its CSRF token expired | A friendly 403 page: "This form has expired. Please go back and try again" |

## 4. The approval workflow

The approval is saved in a database transaction first. The signal is sent
only after it commits (`transaction.on_commit`), and each receiver handles
its own failures.

| Situation | What the system does | What the editor sees |
|---|---|---|
| A database error while saving the approval | The transaction rolls back: still unapproved; no signal, no emails, no POST; error logged | The 500 page; the article is still in the queue |
| The email server rejects or is unreachable (`SMTPException`, `OSError`) | `email_subscribers` catches it and logs it; approval stands | "Approved, but the subscriber emails couldn't be sent" (amber) |
| Some addresses fail | `send_mass_mail` reports the number sent; the shortfall is logged | "Approved. Emailed 40 of 42 subscribers" |
| No subscribers | Nothing to send | "Approved. No subscribers to email yet" |
| `/api/approved/` doesn't answer within 5 seconds (`requests.Timeout`) | `log_to_api` catches it and logs it | Approval message, plus "The approval couldn't be logged" (amber) |
| The server can't be reached (`requests.ConnectionError`) | Caught and logged as above | As above |
| The endpoint answers 4xx or 5xx | `raise_for_status()` raises `HTTPError`, which is caught and logged with the status code | As above |
| The endpoint gets a non-approved or missing article ID | **400** / **404** from the endpoint; logged by the receiver | As above |
| The editor's API token is missing | The receiver creates it (`Token.objects.get_or_create`) before posting | Nothing unusual |

**Recovering a missing log entry:** the approval log page lists approved
articles without a log entry, and the admin can re-send them with an admin
action. The source of truth, `approved` on the article, is always correct.

## 5. API errors

| Situation | Response |
|---|---|
| Malformed JSON in the request body | **400** `{"detail": "JSON parse error …"}` |
| A wrong content type (e.g. plain text) | **415 Unsupported Media Type** |
| An unsupported method | **405** |
| A page number past the end (`?page=999`) | **404** `{"detail": "Invalid page."}` |
| A filter value that isn't a number (`?publisher=abc`) | Ignored safely: the filter is applied only to valid whole numbers |
| Any unexpected error | **500**; the full traceback goes to the log; with `DEBUG=False` no details are returned |

## 6. Deleting safely

| When this is deleted | Effect | Rule |
|---|---|---|
| A journalist with articles | **Refused**: the admin deactivates the account instead, keeping the articles' authorship | `Article.author`: `PROTECT` |
| A publication with articles | **Refused**: its editors see "can't be deleted yet" with the number of articles, and nothing changes | `Article.publisher`: `PROTECT`, checked first by the delete page |
| A publication's last editor removed | **Refused**: "Choose at least one editor." | Publication form validation |
| A journalist removed from a publication | Their existing articles stay in it; editing one asks them to choose a publication they still write for, instead of silently making it independent | Article form and model `clean()` |
| An editor who approved articles | The articles stay approved; `approved_by` becomes empty | `SET_NULL` |
| An article | Removed from newsletters; its approval-log entry keeps the copied title | Junction rows deleted; `ApprovalLog.article`: `SET_NULL` |
| A journalist's newsletter | Deleted; its articles are unaffected | Junction rows only |

Every delete by a user goes through a confirmation page (web) or a DELETE
request (API), and only the right roles in scope may do it.

## 7. Database and server

| Situation | Handling |
|---|---|
| MariaDB down | `OperationalError` → logged → the 500 page |
| A dropped connection between requests | `CONN_HEALTH_CHECKS = True` reconnects |
| Migrations not applied | `showmigrations` in the README's setup checklist |
| A failed migration on MariaDB (no transactional schema changes) | Back up with `mariadb-dump` first; restore, fix and re-run |

## 8. Logging

`settings.LOGGING` writes to `logs/truth_reckoning.log` (not committed):

| Logged | Level |
|---|---|
| Unhandled errors | ERROR, with traceback |
| Email failures and API-log failures in the approval workflow | ERROR, with the article ID |
| Each approval: article ID, editor, number of emails sent | INFO |
| Refused approvals and permission failures in the API | WARNING |

Passwords, tokens and reader email addresses are never written to the log.

## 9. Failure tests

- A failing email backend still leaves the article approved.
- `requests.post` raising `ConnectionError`, `Timeout` or `HTTPError` still
  leaves the article approved, with the failure logged.
- A refused approval (wrong role or scope) sends no email and no POST.
- A rolled-back approval sends nothing (the signal only fires on commit).
- Invalid article and newsletter data gets 400 (API) or the form again (web).
- Deleting a journalist with articles is refused.
- Approving twice gets 409 and sends nothing the second time.
