"""The approval signal and its receivers (task step 4, Option 1).

When an editor approves an article, Article.approve() saves the approval
and, once the database transaction has committed, calls
announce_approval(), which sends the custom `article_approved` signal.
Two receivers listen for it:

1. email_subscribers - emails the article to every reader who follows its
   journalist or its publication (one email each).
2. log_to_api - POSTs the article to the app's own REST endpoint,
   /api/approved/, using the `requests` module.

A custom signal is used instead of post_save because post_save fires on
every save of every article, and would need extra code to detect the
moment of approval. See Planning/diagrams/approval_sequence.png.
"""

import logging

import requests
from django.conf import settings
from django.dispatch import Signal, receiver
from rest_framework.authtoken.models import Token

from .emails import send_approved_article

logger = logging.getLogger(__name__)

# Sent with: article (the Article), approved_by (the editor)
article_approved = Signal()

API_TIMEOUT_SECONDS = 5


def announce_approval(article, editor):
    """Send article_approved and collect what each receiver reports.

    send_robust() means an unexpected error in one receiver is caught and
    logged, and can't stop the other receiver from running.
    """
    results = {}
    responses = article_approved.send_robust(
        sender=article.__class__, article=article, approved_by=editor
    )
    for receiver_function, response in responses:
        if isinstance(response, Exception):
            logger.error("Receiver %s failed for article %s: %r",
                         receiver_function.__name__, article.pk, response)
            response = None
        results[receiver_function.__name__] = response
    logger.info("Article %s approved by %s: %s", article.pk, editor, results)
    return results


@receiver(article_approved)
def email_subscribers(sender, article, approved_by, **kwargs):
    """Email the article to its subscribers.

    Returns how many emails were sent, or None if the email server failed
    (the error is logged in news/emails.py).
    """
    return send_approved_article(article)


@receiver(article_approved)
def log_to_api(sender, article, approved_by, **kwargs):
    """POST the approved article to /api/approved/.

    Authenticates with the approving editor's API token (created if they
    don't have one yet). Returns True on success, False on failure; a
    failure is logged and never undoes the approval.
    """
    url = f"{settings.SITE_URL}/api/approved/"
    token, _ = Token.objects.get_or_create(user=approved_by)
    try:
        response = requests.post(
            url,
            json={"article": article.pk},
            headers={"Authorization": f"Token {token.key}"},
            timeout=API_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        logger.error("Could not log article %s at %s: %s",
                     article.pk, url, error)
        return False
    return True
