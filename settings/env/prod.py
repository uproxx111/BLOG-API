from decouple import config

from settings.base import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = config("BLOG_ALLOWED_HOSTS", default="", cast=lambda v: [h for h in v.split(",") if h])

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config("BLOG_DB_NAME", default="blog"),
        "USER": config("BLOG_DB_USER", default="blog"),
        "PASSWORD": config("BLOG_DB_PASSWORD", default=""),
        "HOST": config("BLOG_DB_HOST", default="localhost"),
        "PORT": config("BLOG_DB_PORT", default="5432"),
    }
}
