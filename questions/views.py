from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from core.utils import paginate

from .forms import AnswerForm, QuestionForm
from .models import ANSWERS_PER_PAGE, Answer, Question, Tag
from .realtime import answer_channel


def render_question_list(request, template, questions, **context):
    page = paginate(questions.with_user_vote(request.user), request)
    return render(request, template, {'page': page, **context})


def index(request):
    return render_question_list(request, 'questions/index.html', Question.objects.newest())


def hot(request):
    return render_question_list(request, 'questions/hot.html', Question.objects.best())


@require_GET
def search(request):
    query = request.GET.get('q', '')[:100].strip()
    return render_question_list(request, 'questions/search.html', Question.objects.search(query).for_cards(), query=query)


@require_GET
def search_suggestions(request):
    query = request.GET.get('q', '')[:100].strip()
    matches = Question.objects.search(query).only('id', 'title')[:8]
    return JsonResponse({'results': [{'title': item.title, 'url': item.get_absolute_url()} for item in matches]})


def tag(request, tag_name):
    current_tag = get_object_or_404(Tag, name=tag_name)
    return render_question_list(
        request, 'questions/tag.html', Question.objects.by_tag(current_tag), tag_name=current_tag.name,
    )


def get_question(request, question_id):
    return get_object_or_404(Question.objects.with_details().with_user_vote(request.user), pk=question_id)


def render_question(request, item, form):
    page = paginate(answers_for(request, item), request, per_page=ANSWERS_PER_PAGE)
    return render(request, 'questions/question.html', {
        'question': item, 'page': page, 'form': form,
        'answer_channel': answer_channel(item.pk),
        'websocket_url': settings.CENTRIFUGO_WS_URL if settings.CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY else '',
    })


def answers_for(request, item):
    return Answer.objects.for_question(item).with_user_vote(request.user)


@never_cache
@require_GET
def answer_fragment(request, question_id):
    item = get_object_or_404(Question, pk=question_id)
    answers = answers_for(request, item)
    page = paginate(answers, request, per_page=ANSWERS_PER_PAGE)
    recent_ids = [
        int(value) for value in request.GET.getlist('new')[:10]
        if len(value) <= 19 and value.isascii() and value.isdecimal() and int(value) < 2**63
    ]
    recent = answers.filter(pk__in=recent_ids).exclude(pk__in=[item.pk for item in page])
    return render(request, 'questions/includes/answer_list.html', {
        'question': item, 'page': page, 'live_answers': recent,
    })


@require_http_methods(['GET', 'HEAD', 'POST'])
def question(request, question_id):
    if request.method == 'POST':
        return post_answer(request, question_id)
    item = get_question(request, question_id)
    return render_question(request, item, AnswerForm(question=item, author=request.user))


@login_required
def post_answer(request, question_id):
    item = get_question(request, question_id)
    form = AnswerForm(request.POST, question=item, author=request.user)
    if form.is_valid():
        return redirect(form.save())
    return render_question(request, item, form)


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def ask(request):
    form = QuestionForm(request.POST if request.method == 'POST' else None, author=request.user)
    if form.is_bound and form.is_valid():
        return redirect(form.save())
    return render(request, 'questions/ask.html', {'form': form})
