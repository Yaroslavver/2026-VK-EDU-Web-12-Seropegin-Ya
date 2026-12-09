# DevHelp — VK EDU Web

DevHelp — сервис вопросов и ответов для разработчиков в духе Stack Overflow.

- **ДЗ1** — статическая верстка в папке `public/`.
- **ДЗ2** — Django-проект: views с данными-заглушками, маршруты, шаблоны с наследованием, пагинация, Docker.
- **ДЗ3** — PostgreSQL, модели и русскоязычная админка. Листинги и страницы вопросов показывают данные из базы.
- **ДЗ4** — регистрация, вход и выход, настройки профиля, публикация вопросов и ответов, голоса и отметка правильного ответа.
- **ДЗ5** — Redis и Celery, обновление ответов через Centrifugo, письма и полнотекстовый поиск PostgreSQL.
- **ДЗ6** — nginx, Gunicorn, отдельный WSGI-пример и нагрузочные замеры ApacheBench.

## Запуск через Docker Compose

При первом запуске нужно создать `.env.docker` из `.env.example`. Задайте свой `SECRET_KEY`, пароль PostgreSQL и два разных случайных значения для `CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY` и `CENTRIFUGO_HTTP_API_KEY`. При обновлении существующего `.env.docker` добавьте из примера `SITE_URL` и `CENTRIFUGO_CLIENT_ALLOWED_ORIGINS`.

```powershell
docker compose up --build -d --wait
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py fill_db 20
```

Сайт доступен на http://localhost/ и http://127.0.0.1:8000/, админка — на http://localhost/admin/. При запуске контейнер `web` применяет миграции, собирает статику и запускает два воркера Gunicorn. nginx читает собранные файлы и аватары из общих томов. Команда `docker compose down` останавливает сервисы и сохраняет тома.

## Запуск с локальным PostgreSQL

1. Нужно создать `.env.local` из `.env.example`. Заполнить `SECRET_KEY` и `POSTGRES_PASSWORD`.
2. Запустить PostgreSQL. Под администратором PostgreSQL создать роль и базу. В интерактивном `psql` с правами администратора выполнить эти команды и ввести пароль из `.env.local` по приглашению:

```sql
CREATE ROLE devhelp LOGIN;
\password devhelp
CREATE DATABASE devhelp OWNER devhelp;
```

3. Выполнить:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py createsuperuser
.\venv\Scripts\python.exe manage.py fill_db 20
.\venv\Scripts\python.exe manage.py runserver
```

## Тестовые данные

`python manage.py fill_db <ratio>` добавляет `ratio` пользователей, профилей и тегов, `10 × ratio` вопросов, `100 × ratio` ответов и `200 × ratio` оценок. Каждый запуск добавляет отдельный набор данных.

- `ratio=20` подходит для быстрой проверки. Чтобы проверить пустые состояния, нужно открыть сайт после миграций, до вызова `fill_db`.
- `ratio=10001` даёт 10 001 пользователя, 10 001 тег, 100 010 вопросов, 1 000 100 ответов и 2 000 200 оценок. Такой запуск рассчитан на отдельную тестовую базу.
- Минимальный коэффициент — 2. При `ratio=1` один пользователь может поставить максимум 110 уникальных оценок.

Команда `fill_db` обновляет в Redis два блока боковой колонки. После ручных изменений в админке кэш можно обновить командой `python manage.py refresh_sidebar`. Celery Beat запускает две задачи пересчёта по расписанию. При пустом кэше Django читает PostgreSQL и сохраняет результат в Redis.

Проверки можно запустить через `docker compose exec web python manage.py test`. Для локального запуска тестов роли PostgreSQL потребуется право создавать тестовую базу.

## Проверка ДЗ4 в браузере

Зарегистрируйте аккаунт через `/signup/`, загрузите JPEG или PNG до 2 МБ в `/profile/` и опубликуйте вопрос. Добавьте ответ, проверьте лайк, смену оценки на дизлайк и отмену повторным нажатием текущей кнопки. Автор вопроса может отметить правильный ответ, выбрать другой или снять отметку. Для проверки прав нужно открыть тот же вопрос под другим аккаунтом и как гость.

## Проверка ДЗ5

1. Создайте вопрос под аккаунтом с email. Откройте его в другом окне или во вкладке инкогнито. После публикации ответа он появится на первой странице без перезагрузки. На последующих страницах появится уведомление.
2. Откройте MailDev на http://127.0.0.1:1080/. После ответа другого участника автору вопроса должно прийти письмо со ссылкой. Проверьте также ответ на собственный вопрос. Такой ответ появляется на странице, а в MailDev новых писем нет.
3. Начните вводить слово из заголовка или текста вопроса в шапке. После паузы появятся подсказки. Enter откроет страницу со всеми совпадениями.
4. Через `docker compose logs worker beat` можно увидеть запуск фоновых задач. Боковая колонка показывает 10 тегов за последние три месяца и 10 участников за последнюю неделю. Интервал обновления по умолчанию составляет пять минут.

Centrifugo работает на `ws://127.0.0.1:8001/connection/websocket`. Браузер загружает [официальный Centrifuge JS SDK](https://github.com/centrifugal/centrifuge-js) версии 5.8.0 из статики проекта. При переносе задайте `SITE_URL` в `.env.docker`. Основной origin подставляется из этой переменной. Дополнительные origin можно указать через пробел в `CENTRIFUGO_CLIENT_ALLOWED_ORIGINS`, включая схему и порт, без пути и завершающего слэша. Если изменился адрес WebSocket, обновите также `CENTRIFUGO_WS_URL`.

Для запуска Django вне Compose нужны доступные Redis, Centrifugo и SMTP. Адреса и ключи указываются в `.env.local`. Celery worker и Beat можно оставить в Compose либо запускать в Linux или WSL командами `celery -A application worker` и `celery -A application beat`.

## Проверка ДЗ6

Откройте http://localhost/sample.html для проверки статики nginx. Динамические страницы, например http://localhost/login/, nginx передаёт Gunicorn с Django. Аватары отдаются через `/uploads/`.

Отдельное WSGI-приложение на http://localhost:8081/ показывает GET и POST как списки пар. Порядок, повторяющиеся имена и пустые значения сохраняются.

```powershell
curl.exe -sS "http://localhost:8081/?tag=nginx&tag=wsgi&empty="
curl.exe -sS -d "text=hello&text=world" "http://localhost:8081/?source=browser"
curl.exe -sS -D - -o NUL -H "Accept-Encoding: gzip" http://localhost/sample.html
```

Для статического файла в заголовках ответа должны быть `Cache-Control` и `Content-Encoding: gzip`. Для проверки прокси-кэша отправьте два запроса на один URL с новым параметром. nginx вернёт сначала `X-Cache-Status: MISS`, затем `HIT`. Кэширование настроено только для маршрута `/benchmark/cached`. Запрос с cookie или `Authorization` обходит кэш.

```powershell
$cacheUrl = "http://localhost/benchmark/cached?probe=$([guid]::NewGuid().ToString('N'))"
curl.exe -sS -D - -o NUL $cacheUrl
curl.exe -sS -D - -o NUL $cacheUrl
```

### Нагрузочные замеры

Для всех пяти замеров используется один документ. В динамическом варианте WSGI читает шаблон и подставляет заголовок во время запроса. Замеры выполнены во внутренней сети Docker Compose на Docker Desktop для Windows с nginx 1.30.8 и Gunicorn 25.3.0. В каждом замере было 5 000 запросов с параллельностью 20. Перед замером каждого маршрута выполнялись 100 прогревочных запросов.

| Сценарий | Запросов/с |
|---|---:|
| Статика напрямую через nginx | 6 261,67 |
| Статика напрямую через Gunicorn | 4 138,87 |
| Динамический документ напрямую через Gunicorn | 4 688,25 |
| Динамический документ через nginx без кэша | 3 855,09 |
| Динамический документ через nginx с прогретым прокси-кэшем | 5 646,94 |

Во всех пяти замерах размер ответа составил 2 351 байт и ошибок было 0. Статика через nginx обслуживала в **1,34 раза** больше запросов в секунду, чем динамический WSGI-ответ напрямую, и в **1,51 раза** больше, чем тот же статический файл через Gunicorn. Прокси-кэш увеличил пропускную способность в **1,46 раза** по сравнению с проксированием того же динамического ответа без кэша.

[Полный вывод ApacheBench](benchmarks/hw6-ab.txt).

Чтобы повторить замеры после запуска Compose:

```powershell
$network = docker inspect --format '{{range $name, $details := .NetworkSettings.Networks}}{{$name}}{{end}}' (docker compose ps -q nginx)
$urls = @(
  'http://nginx/sample.html',
  'http://wsgi:8081/sample.html',
  'http://wsgi:8081/benchmark/dynamic',
  'http://nginx/benchmark/dynamic',
  'http://nginx/benchmark/cached'
)
foreach ($url in $urls) {
    docker run --rm --network $network httpd:2.4-alpine ab -q -n 100 -c 10 $url | Out-Null
    docker run --rm --network $network httpd:2.4-alpine ab -q -n 5000 -c 20 $url
}
```

## Переменные окружения

Пример настроек хранится в `.env.example`. Файлы `.env.local` и `.env.docker` игнорируются Git.

| Переменная | Назначение |
|---|---|
| `SECRET_KEY` | Секретный ключ Django |
| `DEBUG` | Режим отладки. Django Debug Toolbar подключается при `True` |
| `ALLOWED_HOSTS` | Разрешённые адреса приложения через запятую |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | База, роль и пароль PostgreSQL |
| `DB_HOST`, `DB_PORT` | Адрес PostgreSQL. Compose задаёт `db:5432` внутри своей сети |
| `INTERNAL_IPS` | Адреса, с которых доступна Debug Toolbar |
| `REDIS_HOST`, `REDIS_PORT` | Адрес Redis |
| `REDIS_CACHE_DB`, `REDIS_BROKER_DB`, `REDIS_BEAT_DB` | Разные базы Redis для кэша, очереди и расписания |
| `SIDEBAR_REFRESH_INTERVAL`, `SIDEBAR_CACHE_TIMEOUT` | Интервал пересчёта и срок хранения кэша в секундах |
| `CENTRIFUGO_WS_URL`, `CENTRIFUGO_API_URL` | Адрес WebSocket для браузера и публикации для worker |
| `CENTRIFUGO_CLIENT_ALLOWED_ORIGINS` | Разрешённые адреса сайта для подключения браузера через пробел |
| `CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY`, `CENTRIFUGO_HTTP_API_KEY` | Ключ подписи JWT и ключ серверного API |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Настройки SMTP. В Compose используется MailDev |
| `DEFAULT_FROM_EMAIL`, `SITE_URL` | Отправитель писем и внешний адрес сайта для ссылок |

## Страницы и маршруты

| URL | Имя маршрута | Страница |
|---|---|---|
| `/` | `questions:index` | новые вопросы |
| `/hot/` | `questions:hot` | лучшие вопросы |
| `/search/?q=…` | `questions:search` | полнотекстовый поиск |
| `/tag/<tag>/` | `questions:tag` | вопросы по тегу, например `/tag/python/` |
| `/question/<id>/` | `questions:question` | вопрос и ответы, например `/question/35/` |
| `/ask/` | `questions:ask` | новый вопрос |
| `/login/` | `core:login` | вход |
| `/logout/` | `core:logout` | выход (POST) |
| `/signup/` | `core:signup` | регистрация |
| `/profile/` | `core:profile` | настройки профиля |

Все списки разбиты на страницы параметром `?page=N`. Некорректные значения (`?page=abc`, `?page=0`, `?page=999`) не ломают страницу: показывается первая или последняя страница.

## Структура

```
application/            настройки проекта (settings.py, urls.py)
core/                   пользователи: вход, регистрация, профиль; общий layout
  templates/core/       base.html, includes/ (header, sidebar, footer, pagination)
  static/core/          Bootstrap, общие стили, картинки
  utils.py              функция paginate()
questions/              вопросы и ответы
  models.py             модели и выборки Django ORM
  management/commands/ команда fill_db
  templates/questions/  листинги, страница вопроса, includes/ (карточки, лайки, теги)
  static/questions/     стили карточек и лайков
public/                 статическая верстка ДЗ1
```

## Статическая верстка ДЗ1

Открыть `public/index.html` в браузере.
