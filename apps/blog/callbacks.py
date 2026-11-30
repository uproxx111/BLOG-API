"""Callbacks for the Unfold admin: environment badge, sidebar, tabs and dashboard."""
import json
from typing import Any

from django.conf import settings
from django.db.models import Count
from django.http import HttpRequest
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.blog.models import Category, Comment, Post
from apps.users.models import CustomUser

ENV_LOCAL = "local"
DASHBOARD_TOP_AUTHORS = 5
PERCENT = 100
CHART_COLOR = "var(--color-primary-600)"


def environment_callback(request: HttpRequest) -> list[str]:
    """Badge near the user menu: orange Local or red Production."""
    if settings.ENV_ID == ENV_LOCAL:
        return [str(_("Local")), "warning"]
    return [str(_("Production")), "danger"]


def drafts_badge(request: HttpRequest) -> str:
    """Number of drafts for the Posts menu item."""
    return str(Post.objects.filter(status=Post.Status.DRAFT).count())


def superuser_only(request: HttpRequest) -> bool:
    """Show a menu item only to superusers."""
    return request.user.is_superuser


def _posts_link(status: str | None = None) -> str:
    url = reverse("admin:blog_post_changelist")
    return f"{url}?status__exact={status}" if status else url


def all_posts_link(request: HttpRequest) -> str:
    return _posts_link()


def published_posts_link(request: HttpRequest) -> str:
    return _posts_link(Post.Status.PUBLISHED)


def draft_posts_link(request: HttpRequest) -> str:
    return _posts_link(Post.Status.DRAFT)


def dashboard_callback(request: HttpRequest, context: dict[str, Any]) -> dict[str, Any]:
    """Data for the admin home page. Everything is counted by the database."""
    post_counts = Post.objects.values("status").annotate(count=Count("id"))
    by_status = {row["status"]: row["count"] for row in post_counts}
    published = by_status.get(Post.Status.PUBLISHED, 0)
    drafts = by_status.get(Post.Status.DRAFT, 0)
    total_posts = published + drafts

    categories = Category.objects.annotate(post_count=Count("post")).order_by("-post_count", "name")
    chart = {
        "labels": [category.name for category in categories],
        "datasets": [
            {
                "label": str(_("Posts")),
                "data": [category.post_count for category in categories],
                "backgroundColor": CHART_COLOR,
                "borderRadius": 4,
            }
        ],
    }

    authors = CustomUser.objects.annotate(post_count=Count("post")).order_by("-post_count", "email")[
        :DASHBOARD_TOP_AUTHORS
    ]

    def share(value: int) -> int:
        return round(value * PERCENT / total_posts) if total_posts else 0

    context.update(
        {
            "cards": [
                {"title": _("Users"), "value": CustomUser.objects.count(), "icon": "group"},
                {"title": _("Published posts"), "value": published, "icon": "check_circle"},
                {"title": _("Drafts"), "value": drafts, "icon": "edit_note"},
                {"title": _("Comments"), "value": Comment.objects.count(), "icon": "forum"},
            ],
            "posts_chart": json.dumps(chart),
            "authors_table": {
                "headers": [_("Author"), _("Posts")],
                "rows": [[author.email, author.post_count] for author in authors],
            },
            "progress": [
                {"title": _("Published"), "value": share(published), "description": f"{published} / {total_posts}"},
                {"title": _("Drafts"), "value": share(drafts), "description": f"{drafts} / {total_posts}"},
            ],
        }
    )
    return context
