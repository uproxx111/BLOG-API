# Blog API

Django 5.2 blog with a custom email user, a `seed` command, an Unfold admin and 50 ORM queries.

## Run

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements/dev.txt
copy .env.example .env        # set BLOG_SECRET_KEY, BLOG_ENV_ID=local
python manage.py migrate
python manage.py seed
python manage.py createsuperuser
python manage.py runserver
```

Settings are chosen by `BLOG_ENV_ID` in `.env` (`local` or `prod`). Apps live in `apps/`.

## Seeding

`python manage.py seed [--users 20] [--posts 100] [--comments 500] [--clear]`

| Argument     | Default | Description                                              |
|--------------|---------|----------------------------------------------------------|
| `--users`    | 20      | Number of users to create                                |
| `--posts`    | 100     | Number of posts to create                                |
| `--comments` | 500     | Number of comments to create (only on published posts)   |
| `--clear`    | off     | Delete comments, posts, tags, categories and non-superusers first |

All users get the password from `SEED_PASSWORD` (`apps/blog/management/commands/seed.py`).
Posts get a random `created_at` in the last 365 days; about 30% are edited 1-30 days later. Comments are created between their post and now.

```
$ python manage.py seed --users 50 --posts 300 --comments 1500
Users:        50 created
Categories:    8 created
Tags:         20 created
Posts:       300 created
Comments:   1500 created
Done in 2.41 seconds
```

## Admin

Open http://127.0.0.1:8000/admin/. Built with Django Unfold: dashboard (cards, bar chart, top authors table,
progress bars), sidebar with a drafts badge, `Ctrl+K` search, post tabs (All / Published / Drafts), filters, row/bulk/list/detail actions,
`Save & publish`, WYSIWYG body, inline comments.

Screenshots go to `docs/screenshots/`: dashboard, post list with filters open, post edit page, user list.
The GitHub link in `UNFOLD["SITE_DROPDOWN"]` (`settings/base.py`) is a placeholder - put your repository URL there.

## Queries

All 50 ORM queries are in `apps/blog/queries.py` (dict `QUERIES`).

| Run                                         | What it does                                          |
|---------------------------------------------|-------------------------------------------------------|
| `python manage.py queries`                  | All queries except 40-44 (they change data)           |
| `python manage.py queries --number 31`      | One query (also works for 40-44)                      |
| `python manage.py queries --number 6 --sql` | Also prints the SQL                                   |

```
$ python manage.py queries --number 31
#31 categories_with_post_count — 1 SQL query
  Testing {'post_count': 17}
  Databases {'post_count': 14}
  Career {'post_count': 13}
  DevOps {'post_count': 13}
  Python {'post_count': 12}
  (8 rows)

$ python manage.py queries --number 6 --sql
#6 has_drafts — 1 SQL query
SELECT 1 AS "a" FROM "blog_post" WHERE "blog_post"."status" = 'draft' LIMIT 1
  True
```

Sample arguments are built from the database in `build_arguments()` (`apps/blog/management/commands/queries.py`).
Queries 40-44 change data: run `python manage.py seed --clear` to get fresh data.


## API

| Method | URL | Who |
|---|---|---|
| POST | `/api/auths/v1/users/register` | everyone |
| POST | `/api/auths/v1/users/login` | everyone (tokens in `X-Access-Token`, `X-Refresh-Token`) |
| POST | `/api/auths/v1/token/refresh` | everyone |
| GET, PATCH | `/api/auths/v1/users/me` | logged in |
| GET | `/api/blog/v1/categories`, `/api/blog/v1/tags` | everyone (cached in Redis) |
| GET | `/api/blog/v1/posts` | everyone (`?category=<slug>`, `?page=N`) |
| POST | `/api/blog/v1/posts` | logged in |
| GET | `/api/blog/v1/posts/<id>` | everyone (draft: only its author) |
| PATCH | `/api/blog/v1/posts/<id>` | the author |
| DELETE | `/api/blog/v1/posts/<id>` | the author or staff |
| GET | `/api/blog/v1/posts/<id>/comments` | everyone |
| POST | `/api/blog/v1/posts/<id>/comments` | logged in |

### How to get a token

Send `POST /api/auths/v1/users/login` with `{"email": "...", "password": "..."}`.
The tokens come in the response headers. Send the access token as `Authorization: Bearer <X-Access-Token>`.
It lives 15 minutes; get a new one with `token/refresh`. Users from `seed` have the password from `SEED_PASSWORD`.

A Postman collection with all endpoints is in `docs/blog-api.postman_collection.json`.

## Redis and Celery

Start Redis:

    docker run -d --name blog-redis -p 6379:6379 redis:7
    docker exec -it blog-redis redis-cli ping

Start the Celery worker in a second terminal (on Windows add `--pool=solo`):

    celery -A settings worker --loglevel=info --pool=solo

Emails are only printed in the worker terminal.
