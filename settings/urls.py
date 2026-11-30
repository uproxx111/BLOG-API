from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from apps.blog.views import CategoryViewSet, PostViewSet, TagViewSet
from apps.users.views import CustomTokenRefreshView, UserViewSet

auths_router = SimpleRouter(trailing_slash=False)
auths_router.register("users", UserViewSet, basename="users")

blog_router = SimpleRouter(trailing_slash=False)
blog_router.register("categories", CategoryViewSet, basename="categories")
blog_router.register("tags", TagViewSet, basename="tags")
blog_router.register("posts", PostViewSet, basename="posts")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auths/v1/token/refresh", CustomTokenRefreshView.as_view(), name="token-refresh"),
    path("api/auths/v1/", include(auths_router.urls)),
    path("api/blog/v1/", include(blog_router.urls)),
]
