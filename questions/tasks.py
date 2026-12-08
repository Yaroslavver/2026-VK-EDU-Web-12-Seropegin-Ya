from smtplib import SMTPException

import requests
from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from .models import Answer
from .realtime import answer_channel


@shared_task(autoretry_for=(requests.RequestException,), retry_backoff=True, max_retries=3)
def publish_new_answer(question_id, answer_id):
    if not settings.CENTRIFUGO_HTTP_API_KEY:
        return
    response = requests.post(
        settings.CENTRIFUGO_API_URL,
        headers={'X-API-Key': settings.CENTRIFUGO_HTTP_API_KEY, 'X-Centrifugo-Error-Mode': 'transport'},
        json={
            'channel': answer_channel(question_id),
            'data': {'answer_id': str(answer_id)},
            'idempotency_key': f'answer-{answer_id}',
        },
        timeout=5,
    )
    response.raise_for_status()
    if error := response.json().get('error'):
        raise RuntimeError(f'Centrifugo could not publish the answer: {error}')


@shared_task(autoretry_for=(SMTPException, OSError), retry_backoff=True, max_retries=3)
def email_question_author(answer_id):
    answer = Answer.objects.select_related('question__author').filter(pk=answer_id).first()
    if not answer:
        return
    question = answer.question
    if answer.author_id == question.author_id or not question.author.email:
        return
    send_mail(
        'Новый ответ на ваш вопрос в DevHelp',
        f'На ваш вопрос «{question.title}» появился новый ответ.\n\n'
        f'{settings.SITE_URL}{question.get_absolute_url()}',
        settings.DEFAULT_FROM_EMAIL,
        [question.author.email],
    )
