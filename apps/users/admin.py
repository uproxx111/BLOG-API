from typing import Any

from django.contrib import admin, messages
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from django.db.models import Count, QuerySet
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import BooleanRadioFilter
from unfold.decorators import action, display
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from apps.users.models import CustomUser


class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ("email", "first_name", "last_name")
        field_classes: dict[str, Any] = {}


class CustomUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = CustomUser
        fields = "__all__"
        field_classes: dict[str, Any] = {}


@admin.register(CustomUser)
class CustomUserAdmin(BaseUserAdmin, ModelAdmin):
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm
    change_password_form = AdminPasswordChangeForm

    list_display = ("user_header", "active_label", "staff_label", "posts_count")
    list_filter = (
        ("is_active", BooleanRadioFilter),
        ("is_staff", BooleanRadioFilter),
    )
    list_filter_submit = True
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)
    filter_horizontal = ("groups", "user_permissions")
    readonly_fields = ("last_login", "date_joined")
    actions = ("activate_users", "deactivate_users")

    fieldsets = (
        (_("Personal info"), {"classes": ["tab"], "fields": ("email", "password", "first_name", "last_name")}),
        (
            _("Permissions"),
            {"classes": ["tab"], "fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        (_("Important dates"), {"classes": ["tab"], "fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ["wide"], "fields": ("email", "first_name", "last_name", "password1", "password2")}),
    )

    def get_queryset(self, request: HttpRequest) -> QuerySet[CustomUser]:
        return super().get_queryset(request).annotate(post_count=Count("post"))

    @display(description=_("User"), header=True)
    def user_header(self, obj: CustomUser) -> list[Any]:
        full_name = f"{obj.first_name} {obj.last_name}".strip() or obj.email
        initials = f"{obj.first_name[:1]}{obj.last_name[:1]}".upper() or obj.email[:1].upper()
        return [full_name, obj.email, initials]

    @display(description=_("Active"), label={"yes": "success", "no": "danger"})
    def active_label(self, obj: CustomUser) -> tuple[str, str]:
        return ("yes", _("Active")) if obj.is_active else ("no", _("Inactive"))

    @display(description=_("Staff"), label={"yes": "info", "no": "warning"})
    def staff_label(self, obj: CustomUser) -> tuple[str, str]:
        return ("yes", _("Staff")) if obj.is_staff else ("no", _("Not staff"))

    @display(description=_("Posts"), ordering="post_count")
    def posts_count(self, obj: CustomUser) -> int:
        return obj.post_count

    @action(description=_("Activate selected users"))
    def activate_users(self, request: HttpRequest, queryset: QuerySet[CustomUser]) -> None:
        updated = queryset.update(is_active=True)
        self.message_user(request, _("Activated users: %(count)d") % {"count": updated}, messages.SUCCESS)

    @action(description=_("Deactivate selected users"))
    def deactivate_users(self, request: HttpRequest, queryset: QuerySet[CustomUser]) -> None:
        updated = queryset.update(is_active=False)
        self.message_user(request, _("Deactivated users: %(count)d") % {"count": updated}, messages.SUCCESS)


admin.site.unregister(Group)


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    """Group again, but with Unfold styles."""
