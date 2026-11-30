from datetime import timedelta
from typing import Any

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connection
from django.db.models import Count, Model, QuerySet
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.blog import queries
from apps.blog.models import Category, Post, Tag

User = get_user_model()

PREVIEW_ROWS = 5
# these change data, so only run with --number
MUTATING_QUERIES = frozenset({40, 41, 42, 43, 44})

SAMPLE_WORD = "django"
SAMPLE_EMAIL_DOMAIN = "example.com"
SAMPLE_SEARCH_TEXT = "docker"
SAMPLE_NAME_PREFIX_LEN = 3
SAMPLE_TAG_NAME = "Django ORM"
SAMPLE_PAGE = 2
SAMPLE_LAST_DAYS = 30
SAMPLE_MIN_POSTS = 5
SAMPLE_DRAFT_AGE_DAYS = 180
SAMPLE_POPULAR_TAG_POSTS = 5


def build_arguments() -> dict[int, dict[str, Any]]:
    """Sample arguments for queries, taken from the database."""
    now = timezone.now()
    newest = Post.objects.order_by("-created_at").first()
    author = User.objects.filter(post__status=Post.Status.PUBLISHED).first()
    categories = list(Category.objects.annotate(n=Count("post")).filter(n__gt=0).order_by("-n")[:2])
    tag_post = Post.objects.annotate(n=Count("tags")).filter(n__gte=2).first()
    tags = list(tag_post.tags.all()[:2]) if tag_post else list(Tag.objects.all()[:2])
    first_category = categories[0] if categories else None
    source, target = (categories[-1], categories[0]) if len(categories) > 1 else (None, None)
    tag = tags[0] if tags else None
    local_date = now.date()
    user = User.objects.exclude(first_name="").first()
    name_text = f"{user.first_name} {user.last_name[:SAMPLE_NAME_PREFIX_LEN]}".lower() if user else ""

    return {
        4: {"slug": newest.slug if newest else ""},
        7: {"page": SAMPLE_PAGE},
        8: {"word": SAMPLE_WORD},
        9: {"domain": SAMPLE_EMAIL_DOMAIN},
        11: {"slugs": [c.slug for c in categories]},
        12: {"year": newest.created_at.year, "month": newest.created_at.month} if newest else {"year": now.year, "month": now.month},
        13: {"days": SAMPLE_LAST_DAYS},
        14: {"start": local_date - timedelta(days=SAMPLE_LAST_DAYS), "end": local_date},
        15: {"email": author.email.upper() if author else ""},
        16: {"tag_slug": tag.slug if tag else ""},
        17: {"category_slug": first_category.slug if first_category else ""},
        21: {"first_slug": tags[0].slug, "second_slug": tags[-1].slug} if tags else {"first_slug": "", "second_slug": ""},
        22: {"text": SAMPLE_SEARCH_TEXT},
        34: {"min_posts": SAMPLE_POPULAR_TAG_POSTS},
        37: {"text": name_text},
        40: {"name": SAMPLE_TAG_NAME},
        41: {"days": SAMPLE_DRAFT_AGE_DAYS},
        42: {"category_slug": first_category.slug if first_category else "", "tag_slug": tag.slug if tag else ""},
        43: {"source_slug": source.slug if source else "", "target_slug": target.slug if target else ""},
    }


class Command(BaseCommand):
    help = "Run the ORM queries from apps/blog/queries.py and show results and SQL query counts."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--number", type=int, help="Run only this query")
        parser.add_argument("--sql", action="store_true", help="Also print the SQL")

    def handle(self, *args: Any, **options: Any) -> None:
        number: int | None = options["number"]
        show_sql: bool = options["sql"]

        if number is not None and number not in queries.QUERIES:
            raise CommandError(f"There is no query number {number}. Choose from 1 to {max(queries.QUERIES)}.")

        numbers = [number] if number is not None else [n for n in queries.QUERIES if n not in MUTATING_QUERIES]
        arguments = build_arguments()
        for current in numbers:
            self._run(current, arguments.get(current, {}), show_sql)

    def _run(self, number: int, arguments: dict[str, Any], show_sql: bool) -> None:
        function = queries.QUERIES[number]
        with CaptureQueriesContext(connection) as context:
            result = function(**arguments)
            if isinstance(result, QuerySet):
                annotations = list(result.query.annotations)
                result = list(result)
            else:
                annotations = []

        count = len(context.captured_queries)
        self.stdout.write(self.style.MIGRATE_HEADING(f"#{number} {function.__name__} — {count} SQL {'query' if count == 1 else 'queries'}"))
        if show_sql:
            for captured in context.captured_queries:
                self.stdout.write(captured["sql"])
        for line in self._format(result, annotations):
            self.stdout.write(f"  {line}")

    def _format(self, result: Any, annotations: list[str]) -> list[str]:
        if isinstance(result, list):
            lines = [self._format_row(row, annotations) for row in result[:PREVIEW_ROWS]]
            lines.append(f"({len(result)} rows)")
            return lines
        if isinstance(result, dict) and any(isinstance(v, list) for v in result.values()):
            items = list(result.items())
            lines = [f"{key}: {len(value)} posts, {value[:2]}" for key, value in items[:PREVIEW_ROWS]]
            lines.append(f"({len(items)} rows)")
            return lines
        return [self._format_row(result, annotations)]

    @staticmethod
    def _format_row(row: Any, annotations: list[str]) -> str:
        if isinstance(row, Model):
            extra = {name: getattr(row, name) for name in annotations}
            return f"{row} {extra}" if extra else str(row)
        return str(row)
