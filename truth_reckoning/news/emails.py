"""Emails to readers. Each reader gets their OWN message, so nobody sees
anyone else's address (Planning/access_control_and_security.md, §8)."""

import logging
from smtplib import SMTPException

from django.conf import settings
from django.core.mail import send_mass_mail
from django.db.models import Q
from django.template.loader import render_to_string

from .models import User

logger = logging.getLogger(__name__)


def readers_following_journalist(journalist):
    """Active readers subscribed to a journalist, with an email address."""
    return (User.objects.filter(role=User.Role.READER, is_active=True,
                                subscribed_journalists=journalist)
            .exclude(email=""))


def readers_for_article(article):
    """Active readers subscribed to an article's journalist OR its
    publication. distinct() means a reader who follows both is listed
    (and emailed) once."""
    follows = Q(subscribed_journalists=article.author)
    if article.publisher_id is not None:
        follows |= Q(subscribed_publishers=article.publisher)
    return (User.objects.filter(follows, role=User.Role.READER,
                                is_active=True)
            .exclude(email="").distinct())


def send_to_readers(readers, subject, template, context):
    """Send one email per reader. Returns how many were sent, or None if
    the email server failed (the error is logged)."""
    context = {**context, "site_url": settings.SITE_URL}
    messages = [
        (subject,
         render_to_string(template, {**context, "reader": reader}),
         None,                      # None = DEFAULT_FROM_EMAIL
         [reader.email])
        for reader in readers
    ]
    if not messages:
        return 0
    try:
        return send_mass_mail(messages)
    except (SMTPException, OSError):
        logger.exception("Could not send '%s' to %d readers", subject,
                         len(messages))
        return None


def send_newsletter(newsletter):
    """Email a newsletter to the readers following its author."""
    return send_to_readers(
        readers_following_journalist(newsletter.author),
        f"Newsletter: {newsletter.title}",
        "news/emails/newsletter.txt",
        {"newsletter": newsletter,
         "articles": newsletter.articles.approved()},
    )


def send_approved_article(article):
    """Email a newly approved article to its subscribers."""
    return send_to_readers(
        readers_for_article(article),
        f"New on Truth Reckoning: {article.title}",
        "news/emails/article_approved.txt",
        {"article": article},
    )
