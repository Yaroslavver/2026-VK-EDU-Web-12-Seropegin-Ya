from datetime import timedelta

import jwt
from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


def answer_channel(question_id):
    return f'answers:{question_id}'


@never_cache
@require_GET
def connection_token(request):
    secret = settings.CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY
    if not secret:
        return JsonResponse({'error': 'Обновления ответов временно недоступны.'}, status=503)
    token = jwt.encode({
        'sub': str(request.user.pk) if request.user.is_authenticated else '',
        'exp': timezone.now() + timedelta(minutes=10),
    }, secret, algorithm='HS256')
    return JsonResponse({'token': token})
