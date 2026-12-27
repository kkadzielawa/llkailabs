import math

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.html import strip_tags
from django.utils import timezone

from .templatetags.technical_content import article_html_cleaner


class PublishedManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(
            status=Post.Status.PUBLISHED,
            publish__lte=timezone.now(),
        )


class Post(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DF", "Draft"
        PUBLISHED = "PB", "Published"

    title = models.CharField(max_length=250)
    slug = models.SlugField(max_length=250, unique_for_date="publish")
    author = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="blog_posts"
    )
    seo_description = models.CharField(
        max_length=320,
        blank=True,
        help_text=(
            "Optional short, plain-text summary for search and social previews. "
            "Aim for one clear sentence."
        ),
    )
    seo_title = models.CharField(
        max_length=250,
        blank=True,
        help_text="Optional search and social title. Defaults to the article title.",
    )
    abstract = models.TextField(
        blank=True,
        help_text="Optional short article summary shown below the title.",
    )

    class Difficulty(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    difficulty = models.CharField(
        max_length=20,
        choices=Difficulty.choices,
        blank=True,
        help_text="Optional reading level for this article.",
    )
    prerequisites = models.TextField(
        blank=True,
        help_text="Optional prerequisites; use one item per line.",
    )
    github_source_url = models.URLField(
        blank=True,
        max_length=500,
        help_text="Optional link to the article's source code or repository.",
    )
    github_repository_url = models.URLField(
        blank=True,
        max_length=500,
        help_text="Optional GitHub repository URL when the source file has its own link.",
    )
    categories = models.ManyToManyField(
        "PostCategory",
        blank=True,
        related_name="posts",
        help_text="Choose broad technical domains. Categories describe the main subject area.",
    )
    tags = models.ManyToManyField(
        "PostTag",
        blank=True,
        related_name="posts",
        help_text="Choose specific technologies, methods, and concepts covered by the article.",
    )
    related_articles = models.ManyToManyField(
        "self",
        blank=True,
        symmetrical=False,
        related_name="related_to",
    )
    body = models.TextField(
        blank=True,
        null=True,
        help_text=(
            "Use language-specific Code styles for blocks and Inline code for fragments. "
            "Inline math: \\(x^2\\) or $x^2$; display math: \\[x^2\\] or $$x^2$$. "
            "AMS equation environments are numbered. Use figures for images with alt text and captions; "
            "Mermaid blocks use the Mermaid code style. See the publishing guide for callouts and footnotes."
        ),
    )
    publish = models.DateTimeField(default=timezone.now)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    status = models.CharField(
        max_length=2,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    objects = models.Manager()
    published = PublishedManager()

    class Meta:
        ordering = ["-publish"]
        indexes = [
            models.Index(fields=["-publish"], name="blog_post_publish_idx"),
            models.Index(
                fields=["status", "publish", "slug"],
                name="blog_post_lookup_idx",
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def author_display_name(self):
        full_name = self.author.get_full_name().strip()
        if full_name:
            return full_name
        if self.author.username.lower() in {"kkadzielawa", "konrad"}:
            return "Konrad Kadzielawa"
        return self.author.username

    def get_absolute_url(self):
        return reverse(
            "blog:post_detail",
            args=[self.publish.year, self.publish.month, self.publish.day, self.slug],
        )

    def clean(self):
        super().clean()
        clean_body = article_html_cleaner().clean(self.body or "")
        has_text = bool(strip_tags(clean_body).strip())
        has_image = "<img" in clean_body
        if self.status == self.Status.PUBLISHED and not (has_text or has_image):
            raise ValidationError(
                {
                    "body": (
                        "Add content that remains visible after article sanitization "
                        "before changing the status to Published."
                    )
                }
            )

    @property
    def reading_time_minutes(self):
        word_count = len(strip_tags(self.body or "").split())
        return max(1, math.ceil(word_count / 200))


class PostCategory(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        help_text="A broad technical domain, such as Retrieval-Augmented Generation.",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "article category"
        verbose_name_plural = "article categories"

    def __str__(self):
        return self.name


class PostTag(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
        help_text="A specific technology or concept, such as vector search or LoRA.",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class PostReference(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="references")
    position = models.PositiveSmallIntegerField(default=1)
    label = models.CharField(max_length=300, blank=True)
    citation = models.TextField(blank=True)
    url = models.URLField(blank=True, max_length=500)

    class Meta:
        ordering = ["position", "pk"]

    def __str__(self):
        return self.label or self.citation or self.url or f"Reference {self.position}"


class LearningSeries(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DF", "Draft"
        PUBLISHED = "PB", "Published"

    title = models.CharField(max_length=250)
    slug = models.SlugField(max_length=250, unique=True)
    description = models.TextField(blank=True)
    learning_objectives = models.TextField(
        blank=True,
        help_text="One objective per line. These describe what learners should be able to do.",
    )
    prerequisites = models.TextField(
        blank=True,
        help_text="One prerequisite per line. Leave empty when the path has no prerequisites.",
    )

    class Difficulty(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    difficulty = models.CharField(
        max_length=20,
        choices=Difficulty.choices,
        blank=True,
        help_text="Optional expected level for the learning path.",
    )
    github_repository_url = models.URLField(
        blank=True,
        max_length=500,
        help_text="Optional companion repository for the full learning path.",
    )
    status = models.CharField(
        max_length=2,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "learning path"
        verbose_name_plural = "learning paths"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blog:learning_series_detail", args=[self.slug])

    @property
    def published_lessons(self):
        cached = getattr(self, "_published_lessons_cache", None)
        if cached is not None:
            return cached
        return list(
            self.lessons.filter(
                post__status=Post.Status.PUBLISHED,
                post__publish__lte=timezone.now(),
            )
            .select_related("post")
            .order_by("position", "pk")
        )

    @property
    def total_reading_time_minutes(self):
        return sum(
            lesson.post.reading_time_minutes
            for lesson in self.published_lessons
            if strip_tags(lesson.post.body or "").strip()
        )


class LearningSeriesLesson(models.Model):
    series = models.ForeignKey(
        LearningSeries,
        on_delete=models.CASCADE,
        related_name="lessons",
    )
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="series_lessons",
    )
    lesson_title = models.CharField(
        max_length=250,
        help_text="Display heading for this lesson, such as 'Lesson 1: Dissecting an LLM'.",
    )
    position = models.PositiveSmallIntegerField(
        help_text="Display order within the series; start with 1 for the first lesson.",
    )

    class Meta:
        ordering = ["position", "pk"]
        verbose_name = "learning path lesson"
        verbose_name_plural = "learning path lessons"
        constraints = [
            models.UniqueConstraint(
                fields=["series", "post"],
                name="blog_series_unique_lesson_post",
            ),
        ]

    def __str__(self):
        return f"{self.series}: {self.lesson_title}"


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    name = models.CharField(max_length=80)
    email = models.EmailField()
    body = models.TextField()
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    # Comments are moderated before they become public. A bot cannot publish
    # directly even if it bypasses the honeypot and form validation.
    active = models.BooleanField(default=False)
    # Store a keyed hash rather than a raw IP address so we can throttle bursts
    # without retaining visitors' network addresses in the database.
    submitter_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)

    class Meta:
        ordering = ["created"]
        indexes = [
            models.Index(fields=["created"], name="blog_comment_created_idx"),
            models.Index(
                fields=["submitter_hash", "created"],
                name="blog_comment_submitter_idx",
            ),
        ]

    def __str__(self):
        return f"Comment by {self.name} on {self.post}"
