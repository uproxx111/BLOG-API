from typing import Any

from django.contrib.auth import get_user_model
from rest_framework.serializers import IntegerField, ModelSerializer

from apps.blog.models import Category, Comment, Post, Tag
from apps.blog.utils import generate_unique_slug

User = get_user_model()


class CategorySerializer(ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class TagSerializer(ModelSerializer):
    class Meta:
        model = Tag
        fields = ("id", "name", "slug")


class UserShortSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "first_name", "last_name")


class PostListSerializer(ModelSerializer):
    author = UserShortSerializer()
    category = CategorySerializer(allow_null=True)
    tags = TagSerializer(many=True)
    comments_count = IntegerField(read_only=True)

    class Meta:
        model = Post
        fields = ("id", "title", "slug", "author", "category", "tags", "comments_count", "created_at")


class PostDetailSerializer(PostListSerializer):
    class Meta(PostListSerializer.Meta):
        fields = (*PostListSerializer.Meta.fields, "body", "updated_at")


class PostWriteSerializer(ModelSerializer):
    """Input: ids. The answer is made with PostDetailSerializer."""

    class Meta:
        model = Post
        fields = ("title", "body", "category", "tags", "status")

    def create(self, validated_data: dict[str, Any]) -> Post:
        validated_data["slug"] = generate_unique_slug(validated_data["title"])
        return super().create(validated_data)


class CommentSerializer(ModelSerializer):
    author = UserShortSerializer()

    class Meta:
        model = Comment
        fields = ("id", "author", "body", "created_at")


class CommentCreateSerializer(ModelSerializer):
    class Meta:
        model = Comment
        fields = ("body",)
