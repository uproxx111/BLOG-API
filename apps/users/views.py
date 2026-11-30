from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED
from rest_framework.viewsets import ViewSet
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.abstracts.mixins import ValidatedDataMixin
from apps.users.serializers import LoginSerializer, RegisterSerializer, UserSerializer

ACCESS_HEADER = "X-Access-Token"
REFRESH_HEADER = "X-Refresh-Token"

# open endpoints: no token needed (and a bad token in the header must not break them)
OPEN = {"permission_classes": [AllowAny], "authentication_classes": []}


class UserViewSet(ValidatedDataMixin, ViewSet):
    @action(detail=False, methods=["post"], url_path="register", **OPEN)
    def register(self, request: Request) -> Response:
        user = self.valid(RegisterSerializer(data=request.data)).save()
        return Response(UserSerializer(user).data, status=HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="login", **OPEN)
    def login(self, request: Request) -> Response:
        user = self.valid(LoginSerializer(data=request.data)).validated_data["user"]
        refresh = RefreshToken.for_user(user)
        headers = {ACCESS_HEADER: str(refresh.access_token), REFRESH_HEADER: str(refresh)}
        return Response(UserSerializer(user).data, status=HTTP_200_OK, headers=headers)

    @action(detail=False, methods=["get", "patch"], url_path="me")
    def me(self, request: Request) -> Response:
        if request.method == "PATCH":
            self.valid(UserSerializer(request.user, data=request.data, partial=True)).save()
        return Response(UserSerializer(request.user).data, status=HTTP_200_OK)


class CustomTokenRefreshView(TokenRefreshView):
    """The new access token goes to the header, not to the body."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request: Request, *args, **kwargs) -> Response:
        response = super().post(request, *args, **kwargs)
        if "access" in response.data:
            response[ACCESS_HEADER] = response.data.pop("access")
        return response
