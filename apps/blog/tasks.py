from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from apps.blog.models import Comment


@shared_task
def send_new_comment_email(comment_id: int) -> None:
    """Tell the author of the post about a new comment."""
    comment = Comment.objects.select_related("post__author", "author").get(pk=comment_id)
    send_mail(
        subject=f'New comment on "{comment.post.title}"',
        message=f"{comment.author.first_name} {comment.author.last_name} wrote:\n\n{comment.body}",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[comment.post.author.email],
    )
