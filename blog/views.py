from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import urlencode
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache

from pages.antispam import client_ip, private_key, reserve_token, submission_limit

from .forms import CommentForm
from .models import LearningSeries, LearningSeriesLesson, Post, PostCategory, PostTag
from .templatetags.technical_content import prepare_article_content


def learning_path_navigation(post_obj):
    current_lessons = list(
        post_obj.series_lessons.filter(
            series__status=LearningSeries.Status.PUBLISHED,
        )
        .select_related("series", "post")
        .order_by("series__title", "position", "pk")
    )
    if not current_lessons:
        return []

    series_ids = {lesson.series_id for lesson in current_lessons}
    lessons_by_series = {}
    for lesson in published_series_lessons().filter(series_id__in=series_ids).order_by(
        "series_id", "position", "pk"
    ):
        lessons_by_series.setdefault(lesson.series_id, []).append(lesson)

    navigation = []
    for current in current_lessons:
        lessons = lessons_by_series.setdefault(current.series_id, [])
        if all(lesson.pk != current.pk for lesson in lessons):
            lessons.append(current)
            lessons.sort(key=lambda lesson: (lesson.position, lesson.pk))

        current_index = next(
            index for index, lesson in enumerate(lessons) if lesson.pk == current.pk
        )
        previous_lesson = lessons[current_index - 1] if current_index > 0 else None
        next_lesson = (
            lessons[current_index + 1]
            if current_index + 1 < len(lessons)
            else None
        )
        if previous_lesson or next_lesson:
            navigation.append(
                {
                    "series": current.series,
                    "current_lesson": current,
                    "lesson_count": len(lessons),
                    "previous_lesson": previous_lesson,
                    "next_lesson": next_lesson,
                }
            )
    return navigation

def article_page_context(post_obj):
    references = list(post_obj.references.all())
    references_anchor_id = "article-references"
    article_html, table_of_contents = prepare_article_content(
        post_obj.body,
        reserved_ids={references_anchor_id} if references else (),
    )
    if references:
        table_of_contents.append(
            {"id": references_anchor_id, "title": "References", "level": 2}
        )

    older_post = Post.published.filter(
        Q(publish__lt=post_obj.publish)
        | Q(publish=post_obj.publish, pk__lt=post_obj.pk)
    ).order_by("-publish", "-pk").first()
    newer_post = Post.published.filter(
        Q(publish__gt=post_obj.publish)
        | Q(publish=post_obj.publish, pk__gt=post_obj.pk)
    ).order_by("publish", "pk").first()

    return {
        "article_html": article_html,
        "table_of_contents": table_of_contents,
        "references": references,
        "references_anchor_id": references_anchor_id,
        "categories": list(post_obj.categories.all()),
        "tags": list(post_obj.tags.all()),
        "related_articles": post_obj.related_articles.filter(
            status=Post.Status.PUBLISHED,
            publish__lte=timezone.now(),
        ).exclude(pk=post_obj.pk).select_related("author").order_by("-publish", "-pk")[:4],
        "previous_post": older_post,
        "next_post": newer_post,
        "learning_path_navigation": learning_path_navigation(post_obj),
    }


def published_series_lessons():
    return LearningSeriesLesson.objects.filter(
        post__status=Post.Status.PUBLISHED,
        post__publish__lte=timezone.now(),
        series__status=LearningSeries.Status.PUBLISHED,
    ).select_related("post", "post__author", "series")


def post_list(request):
    now = timezone.now()
    categories = list(
        PostCategory.objects.filter(
            posts__status=Post.Status.PUBLISHED,
            posts__publish__lte=now,
        )
        .distinct()
        .order_by("name")
    )
    tags = list(
        PostTag.objects.filter(
            posts__status=Post.Status.PUBLISHED,
            posts__publish__lte=now,
        )
        .distinct()
        .order_by("name")
    )
    learning_paths = list(
        LearningSeries.objects.filter(
            status=LearningSeries.Status.PUBLISHED,
            lessons__post__status=Post.Status.PUBLISHED,
            lessons__post__publish__lte=now,
        )
        .distinct()
        .order_by("title")
    )

    categories_by_id = {str(item.pk): item for item in categories}
    tags_by_id = {str(item.pk): item for item in tags}
    paths_by_slug = {item.slug: item for item in learning_paths}
    query = request.GET.get("q", "").strip()[:120]
    category = categories_by_id.get(request.GET.get("category", ""))
    tag = tags_by_id.get(request.GET.get("tag", ""))
    learning_path = paths_by_slug.get(request.GET.get("learning_path", ""))

    difficulty_choices = dict(Post.Difficulty.choices)
    difficulty = request.GET.get("difficulty", "")
    if difficulty not in difficulty_choices:
        difficulty = ""

    sort_options = (
        ("newest", "Newest first"),
        ("oldest", "Oldest first"),
        ("updated", "Recently updated"),
    )
    sort_by = request.GET.get("sort", "newest")
    if sort_by not in {value for value, _label in sort_options}:
        sort_by = "newest"

    path_lesson_queryset = LearningSeriesLesson.objects.filter(
        post__status=Post.Status.PUBLISHED,
        post__publish__lte=now,
        series__status=LearningSeries.Status.PUBLISHED,
    ).select_related("series").only(
        "id", "post_id", "series_id", "series__title", "series__slug"
    )
    post_queryset = (
        Post.published.only(
            "id",
            "title",
            "slug",
            "author_id",
            "author__first_name",
            "author__last_name",
            "author__username",
            "seo_description",
            "abstract",
            "difficulty",
            "body",
            "publish",
            "created",
            "updated",
        )
        .select_related("author")
        .prefetch_related(
            "categories",
            "tags",
            Prefetch(
                "series_lessons",
                queryset=path_lesson_queryset,
                to_attr="published_series_lessons",
            ),
        )
    )

    if query:
        post_queryset = post_queryset.filter(
            Q(title__icontains=query)
            | Q(body__icontains=query)
            | Q(seo_description__icontains=query)
            | Q(abstract__icontains=query)
        )
    if category:
        post_queryset = post_queryset.filter(categories=category)
    if tag:
        post_queryset = post_queryset.filter(tags=tag)
    if difficulty:
        post_queryset = post_queryset.filter(difficulty=difficulty)
    if learning_path:
        post_queryset = post_queryset.filter(
            series_lessons__series=learning_path,
            series_lessons__series__status=LearningSeries.Status.PUBLISHED,
        )
    if category or tag or learning_path:
        post_queryset = post_queryset.distinct()

    if sort_by == "oldest":
        post_queryset = post_queryset.order_by("publish", "pk")
    elif sort_by == "updated":
        post_queryset = post_queryset.order_by("-updated", "-pk")
    else:
        post_queryset = post_queryset.order_by("-publish", "-pk")

    filter_params = {}
    if query:
        filter_params["q"] = query
    if category:
        filter_params["category"] = category.pk
    if tag:
        filter_params["tag"] = tag.pk
    if difficulty:
        filter_params["difficulty"] = difficulty
    if learning_path:
        filter_params["learning_path"] = learning_path.slug
    if sort_by != "newest":
        filter_params["sort"] = sort_by

    paginator = Paginator(post_queryset, 12)
    page_number = request.GET.get("page", 1)
    posts = paginator.get_page(page_number)
    return render(
        request,
        "blog/post/list.html",
        {
            "posts": posts,
            "query": query,
            "categories": categories,
            "tags": tags,
            "learning_paths": learning_paths,
            "selected_category": category,
            "selected_tag": tag,
            "difficulty_options": Post.Difficulty.choices,
            "selected_difficulty": difficulty,
            "selected_learning_path": learning_path,
            "sort_options": sort_options,
            "selected_sort": sort_by,
            "filters_active": bool(filter_params),
            "filter_query": urlencode(filter_params),
            "page_numbers": paginator.get_elided_page_range(
                posts.number, on_each_side=2, on_ends=1
            ),
        },
    )


def learning_series_detail(request, slug):
    series = get_object_or_404(
        LearningSeries.objects.filter(
            status=LearningSeries.Status.PUBLISHED,
            lessons__post__status=Post.Status.PUBLISHED,
            lessons__post__publish__lte=timezone.now(),
        )
        .distinct()
        .prefetch_related(
            Prefetch(
                "lessons",
                queryset=published_series_lessons(),
                to_attr="_published_lessons_cache",
            )
        ),
        slug=slug,
    )
    return render(request, "blog/series_detail.html", {"series": series})


@never_cache
def post_detail(request, year, month, day, post):
    post_obj = get_object_or_404(
        Post.published.select_related("author"),
        slug=post,
        publish__year=year,
        publish__month=month,
        publish__day=day,
    )
    comments = post_obj.comments.filter(active=True)
    form = CommentForm()
    series_lessons = (
        post_obj.series_lessons.filter(
            series__status=LearningSeries.Status.PUBLISHED,
        )
        .select_related("series")
        .order_by("series__title", "position")
    )
    return render(
        request,
        "blog/post/detail.html",
        {
            "post": post_obj,
            "comments": comments,
            "form": form,
            "series_lessons": series_lessons,
            **article_page_context(post_obj),
        },
    )


@never_cache
@require_POST
def post_comment(request, post_id):
    post_obj = get_object_or_404(Post.published, id=post_id)
    status = 200
    retry = submission_limit(request, "comment")
    form_data = request.POST.copy()
    if getattr(request.user, "is_authenticated", False):
        full_name = request.user.get_full_name().strip() or getattr(
            request.user, "username", ""
        )
        if full_name.lower() in {"kkadzielawa", "konrad"}:
            full_name = "Konrad Kadzielawa"
        form_data["name"] = full_name

        user_email = getattr(request.user, "email", "")
        if user_email:
            form_data["email"] = user_email

    form = CommentForm(data=form_data)
    if retry:
        form.add_error(None, "Too many attempts. Please try again in 15 minutes.")
        status = 429
    elif form.is_valid():
        retry = submission_limit(request, "comment", form.cleaned_data["email"])
        if retry:
            form.add_error(None, "You have submitted several comments recently. Please try again in 15 minutes.")
            status = 429
        elif reserve_token(form):
            form.add_error(None, "This comment was already submitted. Please reload the form before adding another.")
            status = 409
        else:
            comment = form.save(commit=False)
            comment.post = post_obj
            comment.active = False
            comment.submitter_hash = private_key("comment:ip", client_ip(request))
            comment.save()
            messages.success(request, "Your comment has been submitted for review.")
            return redirect(f"{post_obj.get_absolute_url()}#comments")
    comments = post_obj.comments.filter(active=True)
    series_lessons = (
        post_obj.series_lessons.filter(
            series__status=LearningSeries.Status.PUBLISHED,
        )
        .select_related("series")
        .order_by("series__title", "position")
    )
    response = render(
        request,
        "blog/post/detail.html",
        {
            "post": post_obj,
            "form": form,
            "comments": comments,
            "series_lessons": series_lessons,
            **article_page_context(post_obj),
        },
        status=status,
    )
    if retry:
        response["Retry-After"] = str(retry)
    return response
