from typing import Any

from django.contrib import admin, messages
from django.db import models
from django.db.models import Count, Prefetch, QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.text import Truncator
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin, TabularInline
from unfold.contrib.filters.admin import (
    AutocompleteSelectFilter,
    ChoicesDropdownFilter,
    MultipleRelatedDropdownFilter,
    RangeDateTimeFilter,
    RelatedDropdownFilter,
)
from unfold.contrib.forms.widgets import WysiwygWidget
from unfold.decorators import action, display
from unfold.forms import PaginationInlineFormSet
from unfold.sections import TableSection

from apps.blog.models import Category, Comment, Post, Tag

COMMENT_PREVIEW_LEN = 60
COMMENTS_PER_PAGE = 10
SECTION_HEIGHT = 300
STATUS_COLORS = {Post.Status.PUBLISHED: "success", Post.Status.DRAFT: "warning"}


class CategoryPostsSection(TableSection):
    verbose_name = _("Posts")
    related_name = "post_set"
    fields = ["title", "status", "created_at"]
    height = SECTION_HEIGHT


class PostCommentsSection(TableSection):
    verbose_name = _("Comments")
    related_name = "comment_set"
    fields = ["author", "body", "created_at"]
    height = SECTION_HEIGHT


class PostsCountMixin:
    """Adds a posts count column."""

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return super().get_queryset(request).annotate(post_count=Count("post"))  # type: ignore[misc]

    @display(description=_("Posts"), ordering="post_count")
    def posts_count(self, obj: Any) -> int:
        return obj.post_count


@admin.register(Category)
class CategoryAdmin(PostsCountMixin, ModelAdmin):
    list_display = ("name", "slug", "posts_count")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}
    list_sections = [CategoryPostsSection]

    def get_queryset(self, request: HttpRequest) -> QuerySet[Category]:
        return super().get_queryset(request).prefetch_related("post_set")


@admin.register(Tag)
class TagAdmin(PostsCountMixin, ModelAdmin):
    list_display = ("name", "slug", "posts_count")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Comment)
class CommentAdmin(ModelAdmin):
    list_display = ("post_title", "author", "body_preview", "created_at")
    list_select_related = ("post", "author")
    list_filter = (
        ("post", AutocompleteSelectFilter),
        ("author", AutocompleteSelectFilter),
        ("created_at", RangeDateTimeFilter),
    )
    list_filter_submit = True
    search_fields = ("body", "author__email", "post__title")
    autocomplete_fields = ("post", "author")

    @display(description=_("Post"), ordering="post__title")
    def post_title(self, obj: Comment) -> str:
        return obj.post.title

    @display(description=_("Comment"))
    def body_preview(self, obj: Comment) -> str:
        return Truncator(obj.body).chars(COMMENT_PREVIEW_LEN)


class CommentInline(TabularInline):
    model = Comment
    formset = PaginationInlineFormSet
    tab = True
    per_page = COMMENTS_PER_PAGE
    extra = 0
    fields = ("author", "body", "created_at")
    readonly_fields = ("created_at",)
    autocomplete_fields = ("author",)
    ordering = ("created_at",)


@admin.register(Post)
class PostAdmin(ModelAdmin):
    list_display = ("post_header", "status_label", "category", "tags_dropdown", "comments_count", "created_at")
    list_select_related = ("author", "category")
    list_filter = (
        ("status", ChoicesDropdownFilter),
        ("category", RelatedDropdownFilter),
        ("tags", MultipleRelatedDropdownFilter),
        ("author", AutocompleteSelectFilter),
        ("created_at", RangeDateTimeFilter),
    )
    list_filter_submit = True
    search_fields = ("title", "body", "author__email")
    list_sections = [PostCommentsSection]
    prepopulated_fields = {"slug": ("title",)}
    autocomplete_fields = ("author", "category", "tags")
    readonly_fields = ("created_at", "updated_at")
    inlines = [CommentInline]
    warn_unsaved_form = True
    formfield_overrides = {models.TextField: {"widget": WysiwygWidget}}

    actions = ("publish_selected", "move_to_drafts")
    actions_row = ("toggle_status",)
    actions_list = ("publish_all_drafts",)
    actions_detail = ("open_comments",)
    actions_submit_line = ("save_and_publish",)

    fieldsets = (
        (_("Content"), {"classes": ["tab"], "fields": ("title", "slug", "body")}),
        (_("Classification"), {"classes": ["tab"], "fields": ("category", "tags", "status")}),
        (_("Meta"), {"classes": ["tab"], "fields": ("author", "created_at", "updated_at")}),
    )

    def get_queryset(self, request: HttpRequest) -> QuerySet[Post]:
        comments = Comment.objects.select_related("author")
        return (
            super()
            .get_queryset(request)
            .annotate(comment_count=Count("comment"))
            .prefetch_related("tags", Prefetch("comment_set", queryset=comments))
        )

    @display(description=_("Post"), header=True)
    def post_header(self, obj: Post) -> list[Any]:
        return [obj.title, obj.author.email, obj.author.email[:2].upper()]

    @display(description=_("Status"), label=STATUS_COLORS, ordering="status")
    def status_label(self, obj: Post) -> tuple[str, str]:
        return obj.status, obj.get_status_display()

    @display(description=_("Tags"), dropdown=True)
    def tags_dropdown(self, obj: Post) -> dict[str, Any]:
        tags = obj.tags.all()
        return {"title": len(tags), "items": [{"title": tag.name} for tag in tags]}

    @display(description=_("Comments"), ordering="comment_count")
    def comments_count(self, obj: Post) -> int:
        return obj.comment_count

    @action(description=_("Publish selected"))
    def publish_selected(self, request: HttpRequest, queryset: QuerySet[Post]) -> None:
        updated = queryset.update(status=Post.Status.PUBLISHED, updated_at=timezone.now())
        self.message_user(request, _("Published posts: %(count)d") % {"count": updated}, messages.SUCCESS)

    @action(description=_("Move to drafts"))
    def move_to_drafts(self, request: HttpRequest, queryset: QuerySet[Post]) -> None:
        updated = queryset.update(status=Post.Status.DRAFT, updated_at=timezone.now())
        self.message_user(request, _("Moved to drafts: %(count)d") % {"count": updated}, messages.SUCCESS)

    @action(description=_("Publish / unpublish"), url_path="toggle-status", permissions=["change"])
    def toggle_status(self, request: HttpRequest, object_id: int) -> HttpResponse:
        post = Post.objects.get(pk=object_id)
        post.status = Post.Status.DRAFT if post.status == Post.Status.PUBLISHED else Post.Status.PUBLISHED
        post.save(update_fields=["status", "updated_at"])
        self.message_user(request, _("Status changed: %(post)s") % {"post": post}, messages.SUCCESS)
        return redirect(reverse("admin:blog_post_changelist"))

    @action(description=_("Publish all drafts"), url_path="publish-all-drafts", permissions=["change"])
    def publish_all_drafts(self, request: HttpRequest) -> HttpResponse:
        updated = Post.objects.filter(status=Post.Status.DRAFT).update(
            status=Post.Status.PUBLISHED, updated_at=timezone.now()
        )
        self.message_user(request, _("Published drafts: %(count)d") % {"count": updated}, messages.SUCCESS)
        return redirect(reverse("admin:blog_post_changelist"))

    @action(description=_("Open comments"), url_path="open-comments")
    def open_comments(self, request: HttpRequest, object_id: int) -> HttpResponse:
        return redirect(f"{reverse('admin:blog_comment_changelist')}?post__id__exact={object_id}")

    @action(description=_("Save & publish"))
    def save_and_publish(self, request: HttpRequest, obj: Post) -> None:
        obj.status = Post.Status.PUBLISHED
        obj.save(update_fields=["status", "updated_at"])
