# Truth Reckoning: User Interface Layout

This document plans what Truth Reckoning looks like and how each kind of
user moves through it. Requirement IDs (FR-x, NFR-x) refer to
`requirements.md`.

## 1. Design principles

- **Reads like a newspaper.** Headlines and article text in a serif font,
  generous line spacing, and the newest story given the most room.
- **Every story shows who stands behind it.** The journalist and the
  publication (or "Independent") appear on every card and article, each
  linking to its own page, because trust in the source is the point of
  the site.
- **Each role has one home base.** Readers have **My feed**, journalists
  their **dashboard**, editors their **review queue**.
- **Status in words.** "Waiting for review" and "Approved" are written
  out, never shown by color alone.
- **Confirm before destroying.** Deleting an article or newsletter goes
  through a confirmation page.

## 2. Visual style

| Element | Choice |
|---|---|
| Framework | Bootstrap 5, plus `news/static/news/css/styles.css` |
| Colors | Ink `#1B1B1B` navigation bar; crimson `#9E1B32` for links, buttons and the brand; paper `#FBFAF7` background. All pairings pass WCAG AA (crimson on paper 7.6 : 1) |
| Type | Headlines and article text: Georgia (serif). Everything else: Bootstrap's system font |
| Article cards | Headline, byline (journalist · publication · date) and the first lines of the text |
| Messages | Bootstrap alerts from Django's messages framework |

The wireframes in section 6 are grey on purpose: they show layout, not
the final colors.

## 3. Site map

![Site map](diagrams/site_map.pdf)

| Color | Pages for |
|---|---|
| Blue | Everyone |
| Green | Readers |
| Yellow | Journalists |
| Red | Editors |
| Purple | Accounts |
| Grey | The admin site and the API |

## 4. Navigation bar by role

| Link | Visitor | Reader | Journalist | Editor |
|---|:---:|:---:|:---:|:---:|
| Truth Reckoning (brand: home) | ✓ | ✓ | ✓ | ✓ |
| Articles | ✓ | ✓ | ✓ | ✓ |
| Publications | ✓ | ✓ | ✓ | ✓ |
| Newsletters | ✓ | ✓ | ✓ | ✓ |
| My feed | — | ✓ | — | — |
| Subscriptions | — | ✓ | — | — |
| My dashboard | — | — | ✓ | — |
| Review queue (with count) | — | — | — | ✓ |
| Approval log | — | — | — | ✓ |
| Log in / Register | ✓ | — | — | — |
| Log out (POST button) | — | ✓ | ✓ | ✓ |

On phones the links fold into Bootstrap's menu button.

## 5. Page inventory

| # | Page | URL | Who | Template |
|---|---|---|---|---|
| 1 | Home: latest approved articles, with search | `/` | Everyone | `news/article_list.html` |
| 2 | Article page | `/articles/<id>/` | Everyone (unapproved: its author and responsible editors only) | `news/article_detail.html` |
| 3 | Publications list | `/publishers/` | Everyone | `news/publisher_list.html` |
| 4 | Publication page: description, editors, journalists, approved articles, Follow button; Edit and Delete buttons for its editors | `/publishers/<id>/` | Everyone | `news/publisher_detail.html` |
| 5 | Journalist page: approved articles, newsletters, publications, Follow button | `/journalists/<id>/` | Everyone | `news/journalist_detail.html` |
| 6 | Newsletters list | `/newsletters/` | Everyone | `news/newsletter_list.html` |
| 7 | Newsletter page: description and its articles | `/newsletters/<id>/` | Everyone | `news/newsletter_detail.html` |
| 8 | My feed | `/feed/` | Readers | `news/feed.html` |
| 9 | My subscriptions | `/subscriptions/` | Readers | `news/subscriptions.html` |
| 10 | Journalist dashboard: my articles (with status) and my newsletters | `/dashboard/` | Journalists | `news/dashboard.html` |
| 11 | New article / edit article | `/articles/new/`, `/articles/<id>/edit/` | Journalists (own); editors (edit, in their scope) | `news/article_form.html` |
| 12 | Delete article | `/articles/<id>/delete/` | The author; responsible editors | `news/confirm_delete.html` |
| 13 | New newsletter / edit newsletter | `/newsletters/new/`, `/newsletters/<id>/edit/` | Journalists (own); editors (edit any) | `news/newsletter_form.html` |
| 14 | Delete newsletter | `/newsletters/<id>/delete/` | The author; editors | `news/confirm_delete.html` |
| 15 | Review queue | `/review/` | Editors | `news/review_queue.html` |
| 16 | Review an article | `/review/<id>/` | Responsible editors | `news/review.html` |
| 17 | Approval log | `/approvals/` | Editors | `news/approval_log.html` |
| 18 | Register (reader, journalist or editor) | `/accounts/register/` | Visitors | `accounts/register.html` |
| 19 | Log in | `/accounts/login/` | Visitors | `accounts/login.html` |
| 20 | Forgot password / set a new password | `/accounts/forgot-password/`, `/accounts/reset/<token>/` | Visitors | `accounts/…` |
| 21 | Error pages | — | Anyone | `403.html`, `404.html`, `500.html` |
| 22 | Admin site | `/admin/` | The site operator (oversight only) | Django's |
| 23 | New publication / edit publication and staff | `/publishers/new/`, `/publishers/<id>/edit/` | Editors (edit: its own editors) | `news/publisher_form.html` |
| 24 | Delete publication | `/publishers/<id>/delete/` | Its editors (refused while it has articles) | `news/publisher_delete.html` |

**Actions that aren't pages** (POST only, each returning to the page it
came from):

| Action | URL |
|---|---|
| Follow / unfollow a publication | `/publishers/<id>/subscribe/` |
| Follow / unfollow a journalist | `/journalists/<id>/subscribe/` |
| Approve an article | `/review/<id>/approve/` |
| Send a newsletter to subscribers | `/newsletters/<id>/send/` |
| Log out | `/accounts/logout/` |

## 6. Wireframes

### 6.1 Home

![Home wireframe](wireframes/home.pdf)

- The newest story gets a large lead card; the rest follow in a grid, 10
  per page.
- The side column lists publications and the latest newsletters, so
  readers can find sources to follow.

### 6.2 Article page

![Article wireframe](wireframes/article.pdf)

- A byline with links to the journalist's and publication's pages.
- For readers, **Follow** buttons for both, which switch to
  **✓ Following** (and back) with one click.
- An unapproved article is visible only to its author and the editors
  responsible for it, under a "Waiting for review" banner.

### 6.3 Journalist dashboard

![Dashboard wireframe](wireframes/dashboard.pdf)

- My articles, each with its publication, status and last update, plus
  Edit and Delete.
- My newsletters, with Edit, **Send to subscribers** and Delete.

### 6.4 Article form

![Article form wireframe](wireframes/article_form.pdf)

- The **Publication** list contains "Independent" plus only the
  publications the journalist belongs to.
- The button says **Submit for review**, so the journalist knows an
  editor will check the article first.

### 6.5 Editor review queue

![Review queue wireframe](wireframes/review_queue.pdf)

- Articles waiting for this editor: their publications' plus independent
  articles, oldest first, so nothing waits too long.

### 6.6 Reviewing an article

![Review wireframe](wireframes/review.pdf)

- The full article, with a **Decision** panel saying how many readers will
  be emailed, then **Approve and publish**, **Edit before approving** and
  **Delete**.

## 7. Key user journeys

### 7.0 An editor sets up a publication

1. Registers as an **Editor** and lands on the **Review queue**, which
   explains that they don't edit any publications yet.
2. **Publications** → **+ New publication**: name, description, website,
   and checklists of editors (they are always included) and journalists.
3. The publication page shows its staff, with **Edit details and staff**
   and **Delete** buttons for its editors only.
4. The journalists ticked can now choose the publication when writing an
   article; its articles appear in its editors' review queues.

### 7.1 A journalist's article reaches readers

1. The journalist opens **My dashboard** → **+ New article**, chooses a
   publication (or Independent) and clicks **Submit for review**.
2. The dashboard shows the article as **Waiting for review**.
3. An editor of that publication sees it in the **Review queue** (count in
   the navigation bar), opens it, reads it, and clicks **Approve and
   publish**.
4. The editor sees "Approved. Emailed 42 subscribers." The article appears
   on the home page, the publication and journalist pages, and the feeds
   of their followers; each follower receives one email; the approval is
   logged at `/api/approved/` and appears in the **Approval log**.

### 7.2 A reader follows a source

1. Registers as a **Reader**.
2. Opens an article and clicks **+ Follow** next to the journalist or
   publication.
3. **My feed** now lists that source's articles, and the reader is emailed
   whenever a new one is approved.
4. **Subscriptions** lists everything followed, each with an **Unfollow**
   button.

### 7.3 A journalist sends a newsletter

1. **My dashboard** → **+ New newsletter**: title, description, and a
   checklist of their approved articles (and others, to curate).
2. **Send to subscribers** emails the newsletter to the readers who follow
   them.

## 8. Messages and error pages

| Situation | What the user sees |
|---|---|
| Something saved, approved, followed or deleted | A green message on the next page |
| A form has errors | The form again, input kept, a red message beside each problem field |
| A visitor opens a page that needs login | The login page, then back to the page they wanted |
| The wrong role for a page (e.g. a reader opening the review queue) | A **403** page: "You don't have access to this page" |
| An article or newsletter outside the user's scope, or that doesn't exist | A **404** page: "We couldn't find that" |
| Approval worked but some emails or the API log failed | Approval stands; an amber message says what couldn't be sent, and the error is logged |
| An unexpected server error | A plain **500** page with no technical details |

## 9. Responsive layout and accessibility

| Screen | Layout |
|---|---|
| Desktop (992 px+) | Article grid of three beside the side column |
| Tablet (576–991 px) | Two cards per row; the side column moves below |
| Phone (under 576 px) | One column; navigation in the menu button; tables scroll inside their box |

- Every field has a visible label; buttons say what they do.
- Text and background colors meet WCAG AA.
- Statuses and verified badges use words, not color alone.
- Everything works with the keyboard alone.
