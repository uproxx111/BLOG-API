from django.db.models import DateTimeField, Model


class AbstractBaseModel(Model):
    """Adds creation and update dates to a model."""

    created_at = DateTimeField(auto_now_add=True)
    updated_at = DateTimeField(auto_now=True)

    class Meta:
        abstract = True
