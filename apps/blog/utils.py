from functools import wraps
from typing import Any, Callable

from django.db.models import Count, Q, QuerySet
from django.utils.text import slugify
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.status import HTTP_404_NOT_FOUND

from apps.blog.models import Post

SLUG_SUFFIX_RESERVE = 10


def generate_unique_slug(title: str) -> str:
    """my-post, my-post-2, my-post-3 ... (the same rule as in seed)."""
    base = slugify(title)[: Post.SLUG_MAX_LEN - SLUG_SUFFIX_RESERVE] or "post"
    used = set(Post.objects.filter(slug__startswith=base).values_list("slug", flat=True))
    slug, number = base, 1
    while slug in used:
        number += 1
        slug = f"{base}-{number}"
    return slug


def visible_posts(user: Any, published_only: bool = False) -> QuerySet[Post]:
    """Published posts, and for a logged in user also own drafts."""
    posts = (
        Post.objects.select_related("author", "category")
        .prefetch_related("tags")
        .annotate(comments_count=Count("comment"))
    )
    if published_only or not user.is_authenticated:
        return posts.filter(status=Post.Status.PUBLISHED)
    return posts.filter(Q(status=Post.Status.PUBLISHED) | Q(author=user))


def find_post(published_only: bool = False) -> Callable:
    """Decorator: find the post by pk or answer 404. The method gets the post instead of pk."""

    def decorator(method: Callable) -> Callable:
        @wraps(method)
        def wrapper(self: Any, request: Request, *args: Any, **kwargs: Any) -> Response:
            pk = kwargs.pop("pk", "")
            post = None
            if str(pk).isdigit():
                post = visible_posts(request.user, published_only).filter(pk=pk).first()
            if post is None:
                return Response({"detail": "Not found."}, status=HTTP_404_NOT_FOUND)
            return method(self, request, post, *args, **kwargs)

        return wrapper

    return decorator
