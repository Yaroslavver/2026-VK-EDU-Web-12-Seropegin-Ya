import json
from email import policy
from email.parser import BytesParser
from html import escape
from pathlib import Path
from urllib.parse import parse_qsl

SAMPLE = Path(__file__).parent / 'core' / 'static' / 'sample.html'
SAMPLE_TITLE = 'DevHelp — проверка веб-серверов'
MAX_FORM_BYTES = 1024 * 1024


def respond(start_response, status, content_type, body, head=False, headers=()):
    start_response(status, [
        ('Content-Type', content_type),
        ('Content-Length', str(len(body))),
        *headers,
    ])
    return [] if head else [body]


def json_response(start_response, status, data, head=False, headers=()):
    body = json.dumps(data, ensure_ascii=False, indent=2).encode('utf-8')
    return respond(start_response, status, 'application/json; charset=utf-8', body, head, headers)


def form_parameters(environ):
    size = int(environ.get('CONTENT_LENGTH') or '0')
    if not 0 <= size <= MAX_FORM_BYTES:
        raise ValueError('Форма должна занимать не больше 1 МБ.')
    content_type = environ.get('CONTENT_TYPE') or 'application/x-www-form-urlencoded'
    body = environ['wsgi.input'].read(size)
    if content_type.split(';', 1)[0].strip().lower() != 'multipart/form-data':
        return parse_qsl(body.decode('utf-8'), keep_blank_values=True, max_num_fields=100)

    mime_header = f'Content-Type: {content_type}\r\n\r\n'.encode('ascii')
    message = BytesParser(policy=policy.default).parsebytes(mime_header + body)
    if not message.is_multipart():
        raise ValueError('Некорректная multipart-форма.')
    fields = []
    for part in message.iter_parts():
        name = part.get_param('name', header='content-disposition')
        if name is not None:
            value = part.get_filename()
            if value is None:
                value = part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8')
            fields.append((name, value))
    return fields


def static_sample(environ, start_response, head):
    start_response('200 OK', [
        ('Content-Type', 'text/html; charset=utf-8'),
        ('Content-Length', str(SAMPLE.stat().st_size)),
    ])
    if head:
        return []
    if wrapper := environ.get('wsgi.file_wrapper'):
        return wrapper(SAMPLE.open('rb'))
    return [SAMPLE.read_bytes()]


def application(environ, start_response):
    path = environ['PATH_INFO']
    method = environ['REQUEST_METHOD']
    head = method == 'HEAD'
    if path not in ('/', '/sample.html', '/benchmark/dynamic'):
        return json_response(start_response, '404 Not Found', {'error': 'Страница не найдена.'}, head)

    allowed = ('GET', 'HEAD', 'POST') if path == '/' else ('GET', 'HEAD')
    if method not in allowed:
        return json_response(start_response, '405 Method Not Allowed', {'error': 'Метод не поддерживается.'},
                             headers=[('Allow', ', '.join(allowed))])
    if path == '/sample.html':
        return static_sample(environ, start_response, head)

    try:
        query = parse_qsl(environ.get('QUERY_STRING', ''), keep_blank_values=True, max_num_fields=100)
        if path == '/':
            form = form_parameters(environ) if method == 'POST' else []
            return json_response(start_response, '200 OK', {'GET': query, 'POST': form}, head)
    except (ValueError, LookupError) as error:
        return json_response(start_response, '400 Bad Request', {'error': str(error)}, head)

    title = dict(query).get('title', SAMPLE_TITLE)
    body = SAMPLE.read_bytes().replace(SAMPLE_TITLE.encode('utf-8'), escape(title).encode('utf-8'))
    return respond(start_response, '200 OK', 'text/html; charset=utf-8', body, head)
