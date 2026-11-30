"""ORM queries for the blog. Run: python manage.py queries"""
from datetime import date, timedelta
from typing import Any, Callable

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import (
    Avg,
    Case,
    Count,
    Exists,
    F,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Coalesce, Concat, TruncMonth
from django.utils import timezone
from django.utils.text import slugify

from apps.blog.models import Category, Comment, Post, Tag

User = get_user_model()

NEWEST_POSTS_COUNT = 5
POSTS_PER_PAGE = 10
EDITED_AFTER = timedelta(hours=1)
UNCATEGORIZED = "Uncategorized"
TOP_AUTHORS_COUNT = 5
HOT_COMMENTS_MIN = 10
NORMAL_COMMENTS_MIN = 3
POPULARITY_HOT = "hot"
POPULARITY_NORMAL = "normal"
POPULARITY_QUIET = "quiet"
FEED_SIZE = 50
NEWEST_WITH_TAGS_SIZE = 20
AVERAGE_DIGITS = 2


def categories_by_name() -> QuerySet[Category]:
    """All categories, A to Z."""
    return Category.objects.order_by("name")


def published_posts() -> QuerySet[Post]:
    """Published posts, newest first."""
    return Post.objects.filter(status=Post.Status.PUBLISHED).order_by("-created_at")


def newest_published_posts() -> QuerySet[Post]:
    """The newest published posts."""
    return published_posts()[:NEWEST_POSTS_COUNT]


def post_by_slug(slug: str) -> Post | None:
    """The post with this slug, or None."""
    return Post.objects.filter(slug=slug).first()


def active_users_count() -> int:
    """Number of active users who are not staff."""
    return User.objects.filter(is_active=True, is_staff=False).count()


def has_drafts() -> bool:
    """True if there is at least one draft."""
    return Post.objects.filter(status=Post.Status.DRAFT).exists()


def published_posts_page(page: int) -> QuerySet[Post]:
    """One page of published posts, newest first."""
    start = (page - 1) * POSTS_PER_PAGE
    return published_posts()[start : start + POSTS_PER_PAGE]


def posts_with_word_in_title(word: str) -> QuerySet[Post]:
    """Posts whose title contains the word (any letter case)."""
    return Post.objects.filter(title__icontains=word)


def users_with_email_domain(domain: str) -> QuerySet[User]:
    """Users whose email ends with @domain."""
    return User.objects.filter(email__iendswith=f"@{domain}")


def posts_without_category() -> QuerySet[Post]:
    """Posts that have no category."""
    return Post.objects.filter(category__isnull=True)


def categories_by_slugs(slugs: list[str]) -> QuerySet[Category]:
    """Categories whose slug is in the list."""
    return Category.objects.filter(slug__in=slugs)


def posts_in_month(year: int, month: int) -> QuerySet[Post]:
    """Posts created in this month of this year."""
    return Post.objects.filter(created_at__year=year, created_at__month=month)


def posts_last_days(days: int) -> QuerySet[Post]:
    """Posts created in the last N days."""
    return Post.objects.filter(created_at__gte=timezone.now() - timedelta(days=days))


def posts_between(start: date, end: date) -> QuerySet[Post]:
    """Posts created from the start day to the end day, both included."""
    return Post.objects.filter(created_at__date__range=(start, end))


def author_published_posts(email: str) -> QuerySet[Post]:
    """Published posts of the author with this email (any letter case)."""
    return published_posts().filter(author__email__iexact=email)


def posts_with_tag(tag_slug: str) -> QuerySet[Post]:
    """Posts that have this tag."""
    return Post.objects.filter(tags__slug=tag_slug)


def comments_in_category(category_slug: str) -> QuerySet[Comment]:
    """Comments on posts of this category."""
    return Comment.objects.filter(post__category__slug=category_slug)


def users_with_published_posts() -> QuerySet[User]:
    """Users with at least one published post, each once."""
    return User.objects.filter(post__status=Post.Status.PUBLISHED).distinct()


def posts_without_tags() -> QuerySet[Post]:
    """Posts that have no tags."""
    return Post.objects.filter(tags__isnull=True)


def users_without_comments() -> QuerySet[User]:
    """Users who never wrote a comment."""
    return User.objects.filter(comment__isnull=True)


def posts_with_both_tags(first_slug: str, second_slug: str) -> QuerySet[Post]:
    """Posts with both tags."""
    return Post.objects.filter(tags__slug=first_slug).filter(tags__slug=second_slug)


def search_posts(text: str) -> QuerySet[Post]:
    """Posts with the text in the title or in the body."""
    return Post.objects.filter(Q(title__icontains=text) | Q(body__icontains=text))


def published_posts_missing_info() -> QuerySet[Post]:
    """Published posts with no category or no tags, each once."""
    return (
        Post.objects.filter(status=Post.Status.PUBLISHED)
        .filter(Q(category__isnull=True) | Q(tags__isnull=True))
        .distinct()
    )


def edited_posts() -> QuerySet[Post]:
    """Posts edited more than an hour after they were created."""
    return Post.objects.filter(updated_at__gt=F("created_at") + EDITED_AFTER)


def comments_by_post_author() -> QuerySet[Comment]:
    """Comments written by the author of the post under their own post."""
    return Comment.objects.filter(author=F("post__author"))


def comments_before_post() -> QuerySet[Comment]:
    """Comments created before their post (must be empty)."""
    return Comment.objects.filter(created_at__lt=F("post__created_at"))


def published_authors_emails() -> list[str]:
    """Unique emails of authors with published posts, A to Z."""
    return list(
        Post.objects.filter(status=Post.Status.PUBLISHED)
        .values_list("author__email", flat=True)
        .distinct()
        .order_by("author__email")
    )


def published_posts_overview() -> list[dict[str, Any]]:
    """One dict per published post: title, author_email, category_name."""
    return list(
        published_posts().values(
            "title",
            author_email=F("author__email"),
            category_name=Coalesce("category__name", Value(UNCATEGORIZED)),
        )
    )


def posts_stats() -> dict[str, Any]:
    """Post counts and first/last post date in one query."""
    return Post.objects.aggregate(
        total=Count("id"),
        published=Count("id", filter=Q(status=Post.Status.PUBLISHED)),
        drafts=Count("id", filter=Q(status=Post.Status.DRAFT)),
        first_post_at=Min("created_at"),
        last_post_at=Max("created_at"),
    )


def average_comments_per_post() -> float:
    """Average comments per published post."""
    result = (
        Post.objects.filter(status=Post.Status.PUBLISHED)
        .annotate(comment_count=Count("comment"))
        .aggregate(average=Avg("comment_count", default=0.0))
    )
    return round(float(result["average"]), AVERAGE_DIGITS)


def categories_with_post_count() -> QuerySet[Category]:
    """Categories with post_count, most posts first, then by name."""
    return Category.objects.annotate(post_count=Count("post")).order_by("-post_count", "name")


def categories_with_published_count() -> QuerySet[Category]:
    """Categories with published_count (0 is included)."""
    return Category.objects.annotate(
        published_count=Count("post", filter=Q(post__status=Post.Status.PUBLISHED))
    ).order_by("name")


def top_authors() -> QuerySet[User]:
    """Top users by number of published posts, with published_count."""
    return User.objects.annotate(
        published_count=Count("post", filter=Q(post__status=Post.Status.PUBLISHED))
    ).order_by("-published_count", "email")[:TOP_AUTHORS_COUNT]


def popular_tags(min_posts: int) -> QuerySet[Tag]:
    """Tags used in at least min_posts posts, with post_count."""
    return Tag.objects.annotate(post_count=Count("post")).filter(post_count__gte=min_posts).order_by("-post_count", "name")


def posts_per_status() -> list[dict[str, Any]]:
    """Number of posts for each status."""
    return list(Post.objects.values("status").annotate(count=Count("id")).order_by("status"))


def users_activity() -> QuerySet[User]:
    """Users with post_count and comment_count."""
    return User.objects.annotate(
        post_count=Count("post", distinct=True),
        comment_count=Count("comment", distinct=True),
    ).order_by("email")


def search_users_by_full_name(text: str) -> QuerySet[User]:
    """Users whose "First Last" contains the text (any letter case)."""
    return User.objects.annotate(
        full_name=Concat("first_name", Value(" "), "last_name"),
    ).filter(full_name__icontains=text)


def published_posts_per_month() -> list[dict[str, Any]]:
    """Published posts per month."""
    return list(
        Post.objects.filter(status=Post.Status.PUBLISHED)
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(count=Count("id"))
        .order_by("month")
    )


def posts_with_popularity() -> QuerySet[Post]:
    """Posts with comment_count and popularity: hot / normal / quiet."""
    return Post.objects.annotate(comment_count=Count("comment")).annotate(
        popularity=Case(
            When(comment_count__gte=HOT_COMMENTS_MIN, then=Value(POPULARITY_HOT)),
            When(comment_count__gte=NORMAL_COMMENTS_MIN, then=Value(POPULARITY_NORMAL)),
            default=Value(POPULARITY_QUIET),
        )
    )


def get_or_create_tag(name: str) -> tuple[Tag, bool]:
    """Get or create a tag by name."""
    return Tag.objects.get_or_create(slug=slugify(name), defaults={"name": name})


def publish_old_drafts(days: int) -> int:
    """Publish drafts older than N days."""
    now = timezone.now()
    return Post.objects.filter(
        status=Post.Status.DRAFT,
        created_at__lt=now - timedelta(days=days),
    ).update(status=Post.Status.PUBLISHED, updated_at=now)


def tag_category_posts(category_slug: str, tag_slug: str) -> int:
    """Add the tag to all posts of the category."""
    tag = Tag.objects.get(slug=tag_slug)
    posts = list(Post.objects.filter(category__slug=category_slug))
    tag.post_set.add(*posts)
    return len(posts)


@transaction.atomic
def merge_categories(source_slug: str, target_slug: str) -> int:
    """Move posts from the source category to the target one, then delete the source."""
    source = Category.objects.get(slug=source_slug)
    target = Category.objects.get(slug=target_slug)
    moved = Post.objects.filter(category=source).update(category=target)
    source.delete()
    return moved


def delete_inactive_users_comments() -> int:
    """Delete comments of inactive users. Returns how many were deleted."""
    _, deleted_per_model = Comment.objects.filter(author__is_active=False).delete()
    return deleted_per_model.get(Comment._meta.label, 0)


def published_feed() -> list[str]:
    """Feed lines: title | author email | category."""
    posts = published_posts().select_related("author", "category")[:FEED_SIZE]
    return [
        f"{post.title} | {post.author.email} | {post.category.name if post.category else UNCATEGORIZED}"
        for post in posts
    ]


def newest_posts_with_tags() -> list[str]:
    """Lines like "title: tag1, tag2"."""
    posts = Post.objects.order_by("-created_at").prefetch_related("tags")[:NEWEST_WITH_TAGS_SIZE]
    return [f"{post.title}: {', '.join(tag.name for tag in post.tags.all())}" for post in posts]


def categories_with_published_posts() -> dict[str, list[str]]:
    """Published post titles for each category."""
    categories = Category.objects.order_by("name").prefetch_related(
        Prefetch("post_set", queryset=published_posts(), to_attr="published_list")
    )
    return {category.name: [post.title for post in category.published_list] for category in categories}


def posts_with_last_comment() -> QuerySet[Post]:
    """Published posts with last_comment, the body of the newest comment."""
    newest_comment = Comment.objects.filter(post=OuterRef("pk")).order_by("-created_at").values("body")[:1]
    return published_posts().annotate(last_comment=Subquery(newest_comment))


def posts_with_staff_comments() -> QuerySet[Post]:
    """Posts with at least one comment from a staff user."""
    staff_comments = Comment.objects.filter(post=OuterRef("pk"), author__is_staff=True)
    return Post.objects.filter(Exists(staff_comments))


def users_with_draft_as_latest_post() -> QuerySet[User]:
    """Users whose newest post is a draft, with latest_post_status."""
    latest_status = Post.objects.filter(author=OuterRef("pk")).order_by("-created_at").values("status")[:1]
    return User.objects.annotate(latest_post_status=Subquery(latest_status)).filter(
        latest_post_status=Post.Status.DRAFT
    )


QUERIES: dict[int, Callable[..., Any]] = {
    1: categories_by_name,
    2: published_posts,
    3: newest_published_posts,
    4: post_by_slug,
    5: active_users_count,
    6: has_drafts,
    7: published_posts_page,
    8: posts_with_word_in_title,
    9: users_with_email_domain,
    10: posts_without_category,
    11: categories_by_slugs,
    12: posts_in_month,
    13: posts_last_days,
    14: posts_between,
    15: author_published_posts,
    16: posts_with_tag,
    17: comments_in_category,
    18: users_with_published_posts,
    19: posts_without_tags,
    20: users_without_comments,
    21: posts_with_both_tags,
    22: search_posts,
    23: published_posts_missing_info,
    24: edited_posts,
    25: comments_by_post_author,
    26: comments_before_post,
    27: published_authors_emails,
    28: published_posts_overview,
    29: posts_stats,
    30: average_comments_per_post,
    31: categories_with_post_count,
    32: categories_with_published_count,
    33: top_authors,
    34: popular_tags,
    35: posts_per_status,
    36: users_activity,
    37: search_users_by_full_name,
    38: published_posts_per_month,
    39: posts_with_popularity,
    40: get_or_create_tag,
    41: publish_old_drafts,
    42: tag_category_posts,
    43: merge_categories,
    44: delete_inactive_users_comments,
    45: published_feed,
    46: newest_posts_with_tags,
    47: categories_with_published_posts,
    48: posts_with_last_comment,
    49: posts_with_staff_comments,
    50: users_with_draft_as_latest_post,
}
