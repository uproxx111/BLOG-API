from django.core.cache import cache
from django.db.models import QuerySet
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED, HTTP_204_NO_CONTENT
from rest_framework.viewsets import ViewSet

from apps.abstracts.mixins import ValidatedDataMixin
from apps.blog.models import Category, Comment, Post, Tag
from apps.blog.permissions import IsAuthorOrStaffForDelete
from apps.blog.serializers import (
    CategorySerializer,
    CommentCreateSerializer,
    CommentSerializer,
    PostDetailSerializer,
    PostListSerializer,
    PostWriteSerializer,
    TagSerializer,
)
from apps.blog.tasks import send_new_comment_email
from apps.blog.utils import find_post, visible_posts

POSTS_PER_PAGE = 10
CACHE_TIMEOUT = 60 * 10
CATEGORIES_CACHE_KEY = "categories"
TAGS_CACHE_KEY = "tags"


class PostPagination(PageNumberPagination):
    page_size = POSTS_PER_PAGE


def cached_list(key: str, queryset: QuerySet, serializer_class: type[BaseSerializer]) -> Response:
    """Take the data from the cache. If it is not there, read the database and fill the cache."""
    data = cache.get(key)
    if data is None:
        data = list(serializer_class(queryset, many=True).data)
        cache.set(key, data, CACHE_TIMEOUT)
    return Response(data, status=HTTP_200_OK)


class CategoryViewSet(ViewSet):
    permission_classes = [AllowAny]

    def list(self, request: Request) -> Response:
        return cached_list(CATEGORIES_CACHE_KEY, Category.objects.order_by("name"), CategorySerializer)


class TagViewSet(ViewSet):
    permission_classes = [AllowAny]

    def list(self, request: Request) -> Response:
        return cached_list(TAGS_CACHE_KEY, Tag.objects.order_by("name"), TagSerializer)


class PostViewSet(ValidatedDataMixin, ViewSet):
    def get_permissions(self) -> list[BasePermission]:
        if self.action in ("list", "retrieve") or (self.action == "comments" and self.request.method == "GET"):
            return [AllowAny()]
        if self.action in ("partial_update", "destroy"):
            return [IsAuthenticated(), IsAuthorOrStaffForDelete()]
        return [IsAuthenticated()]

    def list(self, request: Request) -> Response:
        posts = visible_posts(request.user, published_only=True).order_by("-created_at", "-id")
        if request.query_params.get("category"):
            posts = posts.filter(category__slug=request.query_params["category"])
        paginator = PostPagination()
        page = paginator.paginate_queryset(posts, request, view=self)
        return paginator.get_paginated_response(PostListSerializer(page, many=True).data)

    @find_post()
    def retrieve(self, request: Request, post: Post) -> Response:
        return Response(PostDetailSerializer(post).data, status=HTTP_200_OK)

    def create(self, request: Request) -> Response:
        post = self.valid(PostWriteSerializer(data=request.data)).save(author=request.user)
        return Response(self.detail_data(request, post), status=HTTP_201_CREATED)

    @find_post()
    def partial_update(self, request: Request, post: Post) -> Response:
        self.check_object_permissions(request, post)  # ViewSet does not call it by itself
        self.valid(PostWriteSerializer(post, data=request.data, partial=True)).save()
        return Response(self.detail_data(request, post), status=HTTP_200_OK)

    @find_post()
    def destroy(self, request: Request, post: Post) -> Response:
        self.check_object_permissions(request, post)
        post.delete()
        return Response(status=HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get", "post"], url_path="comments")
    @find_post(published_only=True)
    def comments(self, request: Request, post: Post) -> Response:
        # no check_object_permissions here: any logged in user may comment
        if request.method == "GET":
            comments = Comment.objects.filter(post=post).select_related("author").order_by("created_at", "id")
            return Response(CommentSerializer(comments, many=True).data, status=HTTP_200_OK)

        comment = self.valid(CommentCreateSerializer(data=request.data)).save(post=post, author=request.user)
        if post.author_id != request.user.id:
            send_new_comment_email.delay(comment.id)  # the id, not the object
        return Response(CommentSerializer(comment).data, status=HTTP_201_CREATED)

    @staticmethod
    def detail_data(request: Request, post: Post) -> dict:
        """Read the post again: only visible_posts() adds comments_count."""
        return PostDetailSerializer(visible_posts(request.user).get(pk=post.pk)).data
