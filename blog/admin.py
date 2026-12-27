from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.db import transaction
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.text import slugify
from django_summernote.admin import SummernoteModelAdmin

from .admin_forms import PostAdminForm
from .models import (
    Comment,
    LearningSeries,
    LearningSeriesLesson,
    Post,
    PostCategory,
    PostReference,
    PostTag,
)
from .views import article_page_context


@admin.action(description="Approve selected comments")
def approve_comments(modeladmin, request, queryset):
    queryset.update(active=True)


@admin.action(description="Hide selected comments")
def hide_comments(modeladmin, request, queryset):
    queryset.update(active=False)


@admin.action(description="Duplicate selected articles as drafts (without learning-path placement)")
@transaction.atomic
def duplicate_as_drafts(modeladmin, request, queryset):
    created_count = 0
    now = timezone.now()
    today = timezone.localdate(now)

    for source in queryset.prefetch_related(
        "categories", "tags", "related_articles", "references"
    ):
        base_slug = slugify(f"{source.slug}-copy")[:240] or "article-copy"
        candidate_slug = base_slug
        suffix = 2
        while Post.objects.filter(slug=candidate_slug, publish__date=today).exists():
            candidate_slug = f"{base_slug[:235]}-{suffix}"
            suffix += 1

        duplicate = Post.objects.create(
            title=f"{source.title[:242]} (copy)",
            slug=candidate_slug,
            author=source.author,
            seo_title=source.seo_title,
            seo_description=source.seo_description,
            abstract=source.abstract,
            difficulty=source.difficulty,
            prerequisites=source.prerequisites,
            github_source_url=source.github_source_url,
            github_repository_url=source.github_repository_url,
            body=source.body,
            publish=now,
            status=Post.Status.DRAFT,
        )
        duplicate.categories.set(source.categories.all())
        duplicate.tags.set(source.tags.all())
        duplicate.related_articles.set(source.related_articles.exclude(pk=source.pk))
        for reference in source.references.all():
            duplicate.references.create(
                position=reference.position,
                label=reference.label,
                citation=reference.citation,
                url=reference.url,
            )
        created_count += 1

    modeladmin.message_user(
        request,
        f"Created {created_count} draft "
        f"{'duplicate' if created_count == 1 else 'duplicates'}. "
        "Learning-path lesson placements were not copied.",
        messages.SUCCESS,
    )


class PostReferenceInline(admin.TabularInline):
    model = PostReference
    extra = 0
    fields = ["position", "label", "citation", "url"]
    ordering = ["position"]


class PostLearningSeriesLessonInline(admin.TabularInline):
    model = LearningSeriesLesson
    fk_name = "post"
    extra = 0
    fields = ["series", "position", "lesson_title"]
    ordering = ["series__title", "position", "pk"]
    autocomplete_fields = ["series"]


@admin.register(Post)
class PostAdmin(SummernoteModelAdmin):
    form = PostAdminForm
    list_display = ["title", "author", "publish", "status", "preview_link"]
    list_filter = ["status", "created", "publish", "author"]
    search_fields = ["title", "body", "abstract", "seo_title"]
    prepopulated_fields = {"slug": ("title",)}
    raw_id_fields = ["author"]
    date_hierarchy = "publish"
    ordering = ["status", "-publish"]
    filter_horizontal = ["categories", "tags", "related_articles"]
    readonly_fields = ["updated", "preview_link"]
    save_on_top = True
    actions = [duplicate_as_drafts]
    inlines = [PostReferenceInline, PostLearningSeriesLessonInline]
    fieldsets = [
        (
            None,
            {
                "fields": (
                    "title",
                    "slug",
                    "author",
                    "publish",
                    "updated",
                    "status",
                    "preview_link",
                ),
                "description": "Drafts stay private. Saving with Published status requires article content.",
            },
        ),
        (
            "Article content",
            {
                "fields": ("body", "markdown_file", "confirm_markdown_replace"),
                "description": (
                    "Use the rich-text editor or import a UTF-8 Markdown file. Importing replaces "
                    "the current body after confirmation. For code, formulas, diagrams, and figures, "
                    "see blog/ARTICLE_AUTHORING.md."
                ),
            },
        ),
        (
            "Article details",
            {
                "fields": (
                    "abstract",
                    "difficulty",
                    "prerequisites",
                    "github_source_url",
                    "github_repository_url",
                    "categories",
                    "tags",
                    "related_articles",
                ),
                "description": (
                    "All fields are optional. Assign this article to one or more learning "
                    "paths using the ordered lesson rows below."
                ),
            },
        ),
        (
            "Search appearance",
            {
                "fields": ("seo_title", "seo_description"),
                "description": (
                    "Optional title and plain-text description for search and social previews. "
                    "The article title is used when the SEO title is empty."
                ),
            },
        ),
    ]
    summernote_fields = ("body",)

    class Media:
        js = ("blog/js/admin-article.js",)

    def get_urls(self):
        custom_urls = [
            path(
                "<path:object_id>/preview/",
                self.admin_site.admin_view(self.preview_view),
                name="blog_post_preview",
            )
        ]
        return custom_urls + super().get_urls()

    @admin.display(description="Preview")
    def preview_link(self, obj):
        if obj is None or obj.pk is None:
            return "Save the article to preview it."
        return format_html(
            '<a class="article-admin-preview-link" href="{}" target="_blank" rel="noopener">Open preview</a>',
            reverse("admin:blog_post_preview", args=[obj.pk]),
        )

    def preview_view(self, request, object_id):
        post = get_object_or_404(Post, pk=object_id)
        if not self.has_view_or_change_permission(request, post):
            raise PermissionDenied

        series_lessons = (
            post.series_lessons.filter(series__status=LearningSeries.Status.PUBLISHED)
            .select_related("series")
            .order_by("series__title", "position")
        )
        response = render(
            request,
            "blog/post/detail.html",
            {
                "post": post,
                "series_lessons": series_lessons,
                "comments": [],
                "preview_mode": True,
                **article_page_context(post),
            },
        )
        response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
        return response


@admin.register(PostCategory)
class PostCategoryAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(PostTag)
class PostTagAdmin(admin.ModelAdmin):
    search_fields = ["name"]


class LearningSeriesLessonInline(admin.TabularInline):
    model = LearningSeriesLesson
    extra = 0
    fields = ["position", "lesson_title", "post"]
    ordering = ["position", "pk"]
    autocomplete_fields = ["post"]


@admin.register(LearningSeries)
class LearningSeriesAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "slug",
        "status",
        "lesson_count",
        "total_reading_time",
        "updated",
    ]
    list_filter = ["status", "updated"]
    search_fields = ["title", "description", "learning_objectives", "prerequisites"]
    prepopulated_fields = {"slug": ("title",)}
    inlines = [LearningSeriesLessonInline]
    fieldsets = [
        (
            None,
            {
                "fields": ("title", "slug", "description", "status"),
                "description": (
                    "Draft paths remain private. Publish a path after its description and "
                    "ordered lessons are ready for readers."
                ),
            },
        ),
        (
            "Learning design",
            {
                "fields": (
                    "learning_objectives",
                    "prerequisites",
                    "difficulty",
                    "github_repository_url",
                )
            },
        ),
    ]

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        published_lessons = LearningSeriesLesson.objects.filter(
            post__status=Post.Status.PUBLISHED,
            post__publish__lte=timezone.now(),
        ).select_related("post").order_by("position", "pk")
        return queryset.prefetch_related(
            Prefetch(
                "lessons",
                queryset=published_lessons,
                to_attr="_published_lessons_cache",
            )
        )

    @admin.display(description="Published lessons")
    def lesson_count(self, obj):
        return len(obj.published_lessons)

    @admin.display(description="Estimated reading time")
    def total_reading_time(self, obj):
        minutes = obj.total_reading_time_minutes
        return f"{minutes} min" if minutes else "—"


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "post", "created", "active"]
    list_filter = ["active", "created", "updated"]
    search_fields = ["name", "email", "body"]
    list_select_related = ["post"]
    ordering = ["created"]
    actions = [approve_comments, hide_comments]
