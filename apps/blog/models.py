from django.conf import settings
from django.db.models import (
    CASCADE,
    SET_NULL,
    CharField,
    ForeignKey,
    ManyToManyField,
    SlugField,
    TextChoices,
    TextField,
)

from apps.abstracts.models import AbstractBaseModel


class Category(AbstractBaseModel):
    NAME_MAX_LEN = 100

    name = CharField(max_length=NAME_MAX_LEN, unique=True)
    slug = SlugField(max_length=NAME_MAX_LEN, unique=True)

    class Meta:
        verbose_name = "category"
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return self.name


class Tag(AbstractBaseModel):
    NAME_MAX_LEN = 50

    name = CharField(max_length=NAME_MAX_LEN, unique=True)
    slug = SlugField(max_length=NAME_MAX_LEN, unique=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class Post(AbstractBaseModel):
    TITLE_MAX_LEN = 200
    SLUG_MAX_LEN = 220
    STATUS_MAX_LEN = 20

    class Status(TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    title = CharField(max_length=TITLE_MAX_LEN)
    slug = SlugField(max_length=SLUG_MAX_LEN, unique=True)
    body = TextField()
    status = CharField(max_length=STATUS_MAX_LEN, choices=Status, default=Status.DRAFT)
    author = ForeignKey(to=settings.AUTH_USER_MODEL, on_delete=CASCADE)
    category = ForeignKey(to=Category, on_delete=SET_NULL, null=True, blank=True)
    tags = ManyToManyField(to=Tag, blank=True)

    def __str__(self) -> str:
        return self.title


class Comment(AbstractBaseModel):
    post = ForeignKey(to=Post, on_delete=CASCADE)
    author = ForeignKey(to=settings.AUTH_USER_MODEL, on_delete=CASCADE)
    body = TextField()

    def __str__(self) -> str:
        return f"{self.author_id}: {self.body[:30]}"
