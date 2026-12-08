from unittest.mock import patch

import jwt
from django.contrib.auth import get_user_model
from django.core import mail
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ANSWERS_PER_PAGE, Answer, AnswerLike, Question, VoteValue
from .tasks import email_question_author, publish_new_answer


class HomeworkFiveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user(username='owner', email='owner@example.org')
        cls.member = users.create_user(username='member')
        cls.question = Question.objects.create(title='Индексы в PostgreSQL', text='Нужна помощь', author=cls.owner)
        cls.other = Question.objects.create(
            title='Ускорение запроса', text='Как оптимизировать соединения в PostgreSQL?', author=cls.owner,
        )

    def test_suggestions_find_prefix_in_title_and_body_and_use_gin_index(self):
        response = self.client.get('/search/suggestions/', {'q': 'Postgr'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item['url'] for item in response.json()['results']], [
            self.question.get_absolute_url(), self.other.get_absolute_url(),
        ])
        self.assertContains(self.client.get('/search/', {'q': 'оптимиз'}), self.other.title)
        self.assertEqual(self.client.get('/search/suggestions/', {'q': '&&&'}).json(), {'results': []})
        with connection.cursor() as cursor:
            cursor.execute('SET LOCAL enable_seqscan = off')
        self.assertIn('question_search_gin', Question.objects.search('Postgr').explain())

    @override_settings(CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY='unit-test-key-for-centrifugo-12345')
    def test_connection_token_is_signed_for_signed_in_and_guest_clients(self):
        secret = 'unit-test-key-for-centrifugo-12345'
        response = self.client.get('/realtime/token/')
        self.assertEqual(jwt.decode(response.json()['token'], secret, algorithms=['HS256'])['sub'], '')
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.client.force_login(self.member)
        response = self.client.get('/realtime/token/')
        self.assertEqual(jwt.decode(response.json()['token'], secret, algorithms=['HS256'])['sub'], str(self.member.pk))

    @patch('questions.forms.email_question_author.delay')
    @patch('questions.forms.publish_new_answer.delay')
    def test_answer_queues_both_tasks_after_commit(self, publish, email):
        self.client.force_login(self.member)
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            response = self.client.post(self.question.get_absolute_url(), {'text': 'Уточните план запроса.'})
            self.assertEqual(response.status_code, 302)
            publish.assert_not_called()
            email.assert_not_called()
        self.assertEqual(len(callbacks), 2)
        answer = self.question.answers.get()
        publish.assert_called_once_with(self.question.pk, answer.pk)
        email.assert_called_once_with(answer.pk)

    @patch('questions.forms.email_question_author.delay')
    @patch('questions.forms.publish_new_answer.delay', side_effect=ConnectionError('Broker unavailable'))
    def test_failed_publication_callback_leaves_saved_answer_and_runs_email_callback(self, publish, email):
        self.client.force_login(self.member)
        with self.assertLogs('django.test', 'ERROR'):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(self.question.get_absolute_url(), {'text': 'Сохранённый ответ.'})
        self.assertEqual(response.status_code, 302)
        answer = self.question.answers.get()
        publish.assert_called_once_with(self.question.pk, answer.pk)
        email.assert_called_once_with(answer.pk)

    @override_settings(SITE_URL='http://devhelp.example', CENTRIFUGO_HTTP_API_KEY='test-api-key')
    @patch('questions.tasks.requests.post')
    def test_tasks_publish_answer_and_send_mail_with_question_link(self, post):
        post.return_value.json.return_value = {'result': {}}
        answer = self.question.answers.create(author=self.member, text='Ответ')
        publish_new_answer(self.question.pk, answer.pk)
        self.assertEqual(post.call_args.kwargs['json']['channel'], f'answers:{self.question.pk}')
        self.assertEqual(post.call_args.kwargs['json']['data'], {'answer_id': str(answer.pk)})
        email_question_author(answer.pk)
        self.assertEqual(mail.outbox[0].to, [self.owner.email])
        self.assertIn(f'http://devhelp.example{self.question.get_absolute_url()}', mail.outbox[0].body)

    def test_author_does_not_get_an_email_for_their_own_answer(self):
        answer = self.question.answers.create(author=self.owner, text='Дополнение автора')
        email_question_author(answer.pk)
        self.assertEqual(len(mail.outbox), 0)

    def test_live_fragment_includes_new_answer_outside_ranked_page_without_duplicates(self):
        answers = Answer.objects.bulk_create([
            Answer(question=self.question, author=self.owner, text=f'Ранний ответ {index}')
            for index in range(ANSWERS_PER_PAGE)
        ])
        AnswerLike.objects.bulk_create([
            AnswerLike(answer=answer, user=self.member, value=VoteValue.UP) for answer in answers
        ])
        new_answer = self.question.answers.create(author=self.member, text='Новый ответ без голосов')
        url = reverse('questions:answer_fragment', args=[self.question.pk])
        self.assertNotContains(self.client.get(url), new_answer.text)
        response = self.client.get(url, {'new': [new_answer.pk, answers[0].pk, 'invalid']})
        self.assertContains(response, new_answer.text, count=1)
        self.assertContains(response, f'id="answer-{answers[0].pk}"', count=1)
        self.assertContains(response, f'Ответы ({ANSWERS_PER_PAGE + 1})')
