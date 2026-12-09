from datetime import timedelta

from dateutil.relativedelta import relativedelta
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone

from questions.models import Answer, Question, Tag

POPULAR_TAGS_KEY = 'sidebar:popular-tags'
BEST_MEMBERS_KEY = 'sidebar:best-members'
SIDEBAR_LIMIT = 10


def get_sidebar():
    return {
        'popular_tags': cache.get_or_set(POPULAR_TAGS_KEY, popular_tags),
        'best_members': cache.get_or_set(BEST_MEMBERS_KEY, best_members),
    }


def popular_tags():
    since = timezone.now() - relativedelta(months=3)
    return list(Tag.objects.popular(since).values_list('name', flat=True)[:SIDEBAR_LIMIT])


def best_members():
    since = timezone.now() - timedelta(days=7)
    scores = dict(Question.objects.top_authors(since, SIDEBAR_LIMIT))
    for author_id, rating in Answer.objects.top_authors(since, SIDEBAR_LIMIT):
        scores[author_id] = max(rating, scores.get(author_id, rating))

    author_ids = sorted(scores, key=lambda author_id: (-scores[author_id], author_id))[:SIDEBAR_LIMIT]
    authors = get_user_model().objects.select_related('profile').in_bulk(author_ids)
    names = []
    for author_id in author_ids:
        if author := authors.get(author_id):
            profile = getattr(author, 'profile', None)
            names.append(profile.nickname if profile and profile.nickname else author.get_username())
    return names


def refresh_sidebar():
    cache.set_many({POPULAR_TAGS_KEY: popular_tags(), BEST_MEMBERS_KEY: best_members()})
