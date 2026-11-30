from rest_framework.serializers import BaseSerializer

class ValidatedDataMixin:
    """Check the data in one place: wrong data -> 400answer."""

    @staticmethod
    def valid(serializer: BaseSerializer) -> BaseSerializer:
    
        serializer.is_valid(raise_exception=True)
        return serializer