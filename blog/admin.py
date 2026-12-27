from django.contrib import admin
from django_summernote.admin import SummernoteModelAdmin

from .models import (
    Comment,
    LearningSeries,
    LearningSeriesLesson,
    Post,
    PostCategory,
    PostReference,
    PostTag,
)


@admin.action(description="Approve selected comments")
def approve_comments(modeladmin, request, queryset):
    queryset.update(active=True)


@admin.action(description="Hide selected comments")
def hide_comments(modeladmin, request, queryset):
    queryset.update(active=False)


class PostReferenceInline(admin.TabularInline):
    model = PostReference
    extra = 0
    fields = ["position", "label", "citation", "url"]
    ordering = ["position"]


@admin.register(Post)
class PostAdmin(SummernoteModelAdmin):
    list_display = ["title", "slug", "author", "publish", "status"]
    list_filter = ["status", "created", "publish", "author"]
    search_fields = ["title", "body"]
    prepopulated_fields = {"slug": ("title",)}
    raw_id_fields = ["author"]
    date_hierarchy = "publish"
    ordering = ["status", "-publish"]
    filter_horizontal = ["categories", "tags", "related_articles"]

    inlines = [PostReferenceInline]
    fieldsets = [
        (
            None,
            {
                "fields": ("title", "slug", "author", "publish", "status", "body"),
                "description": (
                    "Use Inline code and language-specific Code styles in the Style menu. "
                    "MathJax accepts inline and display TeX; code blocks, Mermaid, callouts, "
                    "figures, and footnotes are covered in blog/ARTICLE_AUTHORING.md."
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
                    "categories",
                    "tags",
                    "related_articles",
                ),
                "description": (
                    "All fields are optional. Learning path and lesson ordering are managed "
                    "in the Learning Series admin's lesson rows."
                ),
            },
        ),
        (
            "Search appearance",
            {
                "fields": ("seo_description",),
                "description": (
                    "Optional plain-text description used in search and social previews. "
                    "Write a concise summary of the article."
                ),
            },
        ),
    ]
    summernote_fields = ("body",)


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
    ordering = ["position"]
    autocomplete_fields = ["post"]


@admin.register(LearningSeries)
class LearningSeriesAdmin(admin.ModelAdmin):
    list_display = ["title", "slug", "status", "updated"]
    list_filter = ["status", "updated"]
    search_fields = ["title", "description"]
    prepopulated_fields = {"slug": ("title",)}
    inlines = [LearningSeriesLessonInline]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "post", "created", "active"]
    list_filter = ["active", "created", "updated"]
    search_fields = ["name", "email", "body"]
    list_select_related = ["post"]
    ordering = ["created"]
    actions = [approve_comments, hide_comments]
