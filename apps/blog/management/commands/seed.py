import random
import re
import time
from datetime import datetime, timedelta
from typing import Any

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from faker import Faker

from apps.blog.models import Category, Comment, Post, Tag

User = get_user_model()

DEFAULT_USERS = 20
DEFAULT_POSTS = 100
DEFAULT_COMMENTS = 500

SEED_PASSWORD = "seed-pass-12345"
BATCH_SIZE = 500

INACTIVE_USER_SHARE = 0.15
STAFF_USER_SHARE = 0.10
PUBLISHED_POST_SHARE = 0.70
NO_CATEGORY_POST_SHARE = 0.10
MAX_TAGS_PER_POST = 5
POST_PARAGRAPHS_MIN = 3
POST_PARAGRAPHS_MAX = 6
COMMENT_SENTENCES_MIN = 1
COMMENT_SENTENCES_MAX = 3

POST_DATE_RANGE_DAYS = 365
EDITED_POST_SHARE = 0.30
EDIT_DELAY_MIN_DAYS = 1
EDIT_DELAY_MAX_DAYS = 30
SECONDS_IN_DAY = 24 * 60 * 60

EMAIL_DOMAINS = ("example.com", "mail.com", "blog.org")
SLUG_SUFFIX_RESERVE = 10

CATEGORY_NAMES = (
    "Python",
    "Django",
    "DevOps",
    "Databases",
    "Frontend",
    "Career",
    "Testing",
    "Architecture",
)
TAG_NAMES = (
    "ORM",
    "REST",
    "Docker",
    "Redis",
    "Celery",
    "PostgreSQL",
    "Git",
    "Linux",
    "CI/CD",
    "Security",
    "Performance",
    "Async",
    "Typing",
    "Pytest",
    "Admin",
    "Migrations",
    "Caching",
    "Deployment",
    "Tips",
    "Beginners",
)
TITLE_TOPICS = (
    "Django ORM",
    "Redis caching",
    "Celery tasks",
    "Docker images",
    "PostgreSQL indexes",
    "REST API design",
    "Python typing",
    "pytest fixtures",
    "Git branches",
    "database migrations",
    "async views",
    "the Django admin",
    "code review",
    "CI pipelines",
    "web security",
)
TITLE_TEMPLATES = (
    "How to use {topic} in a real project",
    "{topic}: a practical guide",
    "10 mistakes with {topic}",
    "Why I like {topic}",
    "Getting started with {topic}",
    "{topic} explained simply",
    "Lessons learned from {topic}",
)


class Command(BaseCommand):
    help = "Fill the database with fake data."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--users", type=int, default=DEFAULT_USERS, help="Number of users to create")
        parser.add_argument("--posts", type=int, default=DEFAULT_POSTS, help="Number of posts to create")
        parser.add_argument("--comments", type=int, default=DEFAULT_COMMENTS, help="Number of comments to create")
        parser.add_argument("--clear", action="store_true", help="Delete existing data before seeding")

    def handle(self, *args: Any, **options: Any) -> None:
        users_count: int = options["users"]
        posts_count: int = options["posts"]
        comments_count: int = options["comments"]
        clear: bool = options["clear"]

        for name, value in (("users", users_count), ("posts", posts_count), ("comments", comments_count)):
            if value < 0:
                raise CommandError(f"--{name} must not be negative, got {value}.")

        started_at = time.monotonic()
        fake = Faker()

        with transaction.atomic():
            if clear:
                self._clear()
            categories_created = self._create_categories()
            tags_created = self._create_tags()
            users_created = self._create_users(fake, users_count)
            posts, published_posts = self._create_posts(fake, posts_count, comments_count)
            comments_created = self._create_comments(fake, published_posts, comments_count)

        self.stdout.write(f"Users:      {users_created:>4} created")
        self.stdout.write(f"Categories: {categories_created:>4} created")
        self.stdout.write(f"Tags:       {tags_created:>4} created")
        self.stdout.write(f"Posts:      {len(posts):>4} created")
        self.stdout.write(f"Comments:   {comments_created:>4} created")
        elapsed = time.monotonic() - started_at
        self.stdout.write(self.style.SUCCESS(f"Done in {elapsed:.2f} seconds"))

    def _clear(self) -> None:
        Comment.objects.all().delete()
        Post.objects.all().delete()
        Tag.objects.all().delete()
        Category.objects.all().delete()
        User.objects.filter(is_superuser=False).delete()
        self.stdout.write(self.style.WARNING("Existing data deleted."))

    def _create_categories(self) -> int:
        existing = set(Category.objects.values_list("slug", flat=True))
        new = [Category(name=name, slug=slugify(name)) for name in CATEGORY_NAMES if slugify(name) not in existing]
        Category.objects.bulk_create(new)
        return len(new)

    def _create_tags(self) -> int:
        existing = set(Tag.objects.values_list("slug", flat=True))
        new = [Tag(name=name, slug=slugify(name)) for name in TAG_NAMES if slugify(name) not in existing]
        Tag.objects.bulk_create(new)
        return len(new)

    def _create_users(self, fake: Faker, count: int) -> int:
        if count == 0:
            return 0
        used_emails = set(User.objects.values_list("email", flat=True))
        password = make_password(SEED_PASSWORD)
        users = []
        for _ in range(count):
            first_name, last_name = fake.first_name(), fake.last_name()
            local = re.sub(r"[^a-z0-9.]", "", f"{first_name}.{last_name}".lower())
            domain = random.choice(EMAIL_DOMAINS)
            email, number = f"{local}@{domain}", 1
            while email in used_emails:
                number += 1
                email = f"{local}{number}@{domain}"
            used_emails.add(email)
            users.append(User(email=email, first_name=first_name, last_name=last_name, password=password))

        staff_count = max(1, round(count * STAFF_USER_SHARE))
        inactive_count = max(1, round(count * INACTIVE_USER_SHARE))
        shuffled = random.sample(users, len(users))
        for user in shuffled[:staff_count]:
            user.is_staff = True
        for user in shuffled[staff_count : staff_count + inactive_count]:
            user.is_active = False

        User.objects.bulk_create(users, batch_size=BATCH_SIZE)
        return len(users)

    def _create_posts(self, fake: Faker, count: int, comments_count: int) -> tuple[list[Post], list[Post]]:
        users = list(User.objects.all())
        if (count or comments_count) and not users:
            raise CommandError("There are no users. Run seed with --users first.")

        posts: list[Post] = []
        if count:
            categories = list(Category.objects.all())
            tags = list(Tag.objects.all())
            used_slugs = set(Post.objects.values_list("slug", flat=True))
            for _ in range(count):
                title = random.choice(TITLE_TEMPLATES).format(topic=random.choice(TITLE_TOPICS))
                slug = self._unique_slug(title, used_slugs)
                is_published = random.random() < PUBLISHED_POST_SHARE
                has_category = categories and random.random() >= NO_CATEGORY_POST_SHARE
                posts.append(
                    Post(
                        title=title,
                        slug=slug,
                        body="\n\n".join(fake.paragraphs(nb=random.randint(POST_PARAGRAPHS_MIN, POST_PARAGRAPHS_MAX))),
                        status=Post.Status.PUBLISHED if is_published else Post.Status.DRAFT,
                        author=random.choice(users),
                        category=random.choice(categories) if has_category else None,
                    )
                )
            Post.objects.bulk_create(posts, batch_size=BATCH_SIZE)
            for post in posts:
                post.tags.set(random.sample(tags, min(len(tags), random.randint(0, MAX_TAGS_PER_POST))))
            self._set_post_dates(posts)

        if posts:
            published_posts = [post for post in posts if post.status == Post.Status.PUBLISHED]
        else:
            published_posts = list(Post.objects.filter(status=Post.Status.PUBLISHED))
        if comments_count and not published_posts:
            raise CommandError("There are no published posts to comment on.")
        return posts, published_posts

    @staticmethod
    def _unique_slug(title: str, used_slugs: set[str]) -> str:
        base = slugify(title)[: Post.SLUG_MAX_LEN - SLUG_SUFFIX_RESERVE]
        slug, number = base, 1
        while slug in used_slugs:
            number += 1
            slug = f"{base}-{number}"
        used_slugs.add(slug)
        return slug

    @staticmethod
    def _set_post_dates(posts: list[Post]) -> None:
        # bulk_create overwrites auto_now dates, so set them after it
        now = timezone.now()
        for post in posts:
            post.created_at = now - timedelta(seconds=random.random() * POST_DATE_RANGE_DAYS * SECONDS_IN_DAY)
            post.updated_at = post.created_at
            if random.random() < EDITED_POST_SHARE:
                delay_days = random.uniform(EDIT_DELAY_MIN_DAYS, EDIT_DELAY_MAX_DAYS)
                post.updated_at = min(post.created_at + timedelta(days=delay_days), now)
        Post.objects.bulk_update(posts, ["created_at", "updated_at"], batch_size=BATCH_SIZE)

    def _create_comments(self, fake: Faker, published_posts: list[Post], count: int) -> int:
        if count == 0:
            return 0
        users = list(User.objects.all())
        now = timezone.now()
        comments = [
            Comment(
                post=post,
                author=random.choice(users),
                body=" ".join(fake.sentences(nb=random.randint(COMMENT_SENTENCES_MIN, COMMENT_SENTENCES_MAX))),
            )
            for post in random.choices(published_posts, k=count)
        ]
        Comment.objects.bulk_create(comments, batch_size=BATCH_SIZE)
        for comment in comments:
            comment.created_at = self._random_moment(comment.post.created_at, now)
            comment.updated_at = comment.created_at
        Comment.objects.bulk_update(comments, ["created_at", "updated_at"], batch_size=BATCH_SIZE)
        return len(comments)

    @staticmethod
    def _random_moment(start: datetime, end: datetime) -> datetime:
        return start + (end - start) * random.random()
