from typing import Any

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password as run_validators
from rest_framework.serializers import CharField, EmailField, ModelSerializer, Serializer, ValidationError

User = get_user_model()


class UserSerializer(ModelSerializer):
    """The answer. Also used for PATCH /me: only first_name and last_name can change."""

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name")
        read_only_fields = ("id", "email")


class RegisterSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "password")
        extra_kwargs = {"password": {"write_only": True}}

    def validate_email(self, value: str) -> str:
        value = value.lower()
        if User.objects.filter(email=value).exists():  # the built-in check ran before .lower()
            raise ValidationError("User with this email already exists.")
        return value

    def validate_password(self, value: str) -> str:
        run_validators(value)
        return value

    def create(self, validated_data: dict[str, Any]) -> Any:
        return User.objects.create_user(**validated_data)  # hashes the password


class LoginSerializer(Serializer):
    email = EmailField()
    password = CharField()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = User.objects.filter(email__iexact=attrs["email"]).first()
        if user is None or not user.check_password(attrs["password"]) or not user.is_active:
            raise ValidationError("Invalid email or password.")
        attrs["user"] = user
        return attrs
