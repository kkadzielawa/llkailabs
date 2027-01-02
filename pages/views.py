import logging

from django.conf import settings
from django.contrib import messages
from django.core.mail import EmailMessage
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache

from blog.models import LearningSeries, LearningSeriesLesson, Post

from .forms import ContactForm
from .antispam import release_token, reserve_token, submission_limit

logger = logging.getLogger(__name__)

FEATURED_ENGINEERING_PROJECTS = (
    {
        "title": "ML Platform Engineering",
        "kind": "Platform architecture",
        "description": (
            "A public study of ML platform systems, with implementation work around "
            "Kubernetes, GitOps, data services, identity, and operations."
        ),
        "stack": "Kubernetes · GitOps · Data infrastructure",
        "url": "https://github.com/kkadzielawa/ml_platform",
    },
    {
        "title": "LLK Investment Research",
        "kind": "Publishing systems",
        "description": (
            "A Django and PostgreSQL publishing platform for long-form market research, "
            "deployed with Docker Compose and GitHub Actions."
        ),
        "stack": "Django · PostgreSQL · Docker",
        "url": "https://github.com/kkadzielawa/llkinvestresearch",
    },
)


def home(request):
    published_articles = list(
        Post.published.select_related("author").order_by("-publish")[:6]
    )
    published_lesson_filter = Q(
        lessons__post__status=Post.Status.PUBLISHED,
        lessons__post__publish__lte=timezone.now(),
    )
    learning_paths = (
        LearningSeries.objects.filter(
            status=LearningSeries.Status.PUBLISHED,
            lessons__post__status=Post.Status.PUBLISHED,
            lessons__post__publish__lte=timezone.now(),
        )
        .annotate(
            published_lesson_count=Count(
                "lessons",
                filter=published_lesson_filter,
                distinct=True,
            )
        )
        .distinct()
        .prefetch_related(
            Prefetch(
                "lessons",
                queryset=(
                    LearningSeriesLesson.objects.filter(
                        post__status=Post.Status.PUBLISHED,
                        post__publish__lte=timezone.now(),
                    )
                    .select_related("post")
                    .order_by("position", "pk")
                ),
                to_attr="_published_lessons_cache",
            )
        )
        .order_by("-updated", "title")[:3]
    )

    return render(
        request,
        "home.html",
        {
            "featured_articles": published_articles[:2],
            "recent_articles": published_articles[2:6],
            "learning_paths": learning_paths,
            "featured_projects": FEATURED_ENGINEERING_PROJECTS,
        },
    )


def learning_paths(request):
    published_lessons = LearningSeriesLesson.objects.filter(
        post__status=Post.Status.PUBLISHED,
        post__publish__lte=timezone.now(),
    ).select_related("post", "post__author", "series").order_by("position", "pk")
    paths = (
        LearningSeries.objects.filter(
            status=LearningSeries.Status.PUBLISHED,
            lessons__post__status=Post.Status.PUBLISHED,
            lessons__post__publish__lte=timezone.now(),
        )
        .distinct()
        .prefetch_related(
            Prefetch(
                "lessons",
                queryset=published_lessons,
                to_attr="_published_lessons_cache",
            )
        )
        .order_by("-updated", "title")
    )
    return render(request, "blog/learning_path_list.html", {"learning_paths": paths})


def projects(request):
    return render(
        request,
        "projects.html",
        {"featured_projects": FEATURED_ENGINEERING_PROJECTS},
    )


@require_http_methods(["GET", "HEAD"])
def robots_txt(request):
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /summernote/",
        "",
        f"Sitemap: {settings.SITE_URL}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def contact(request):
    form = ContactForm(request.POST if request.method == "POST" else None)
    status = 200
    retry = submission_limit(request, "contact") if request.method == "POST" else 0

    if retry:
        form.add_error(None, "Too many attempts. Please try again in 15 minutes.")
        status = 429
    elif request.method == "POST" and form.is_valid():
        retry = submission_limit(request, "contact", form.cleaned_data["email"])
        if retry:
            form.add_error(
                None,
                "Too many messages were submitted recently. Please wait a few minutes before trying again.",
            )
            response = render(request, "contact.html", {"form": form}, status=429)
            response["Retry-After"] = str(retry)
            return response

        if reserve_token(form):
            form.add_error(None, "This message was already submitted. Please reload the form before sending another.")
            return render(request, "contact.html", {"form": form}, status=409)

        cleaned_data = form.cleaned_data
        service_value = cleaned_data.get("service")
        service = (
            dict(form.fields["service"].choices).get(service_value, "General inquiry")
            if service_value
            else "General inquiry"
        )
        subject = f"LLK AI Labs contact: {cleaned_data['name']} ({service})"
        message = (
            f"Name: {cleaned_data['name']}\n"
            f"Email: {cleaned_data['email']}\n"
            f"Service: {service}\n\n"
            f"Message:\n{cleaned_data['message']}"
        )

        email = EmailMessage(
            subject=subject,
            body=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=settings.CONTACT_FORM_RECIPIENTS,
            reply_to=[cleaned_data["email"]],
        )

        try:
            if email.send(fail_silently=False) != 1:
                raise RuntimeError("Email backend did not accept the contact message")
        except Exception:
            release_token(form)
            status = 503
            logger.exception("Contact form delivery failed")
            messages.error(
                request,
                "Your message could not be delivered right now. Please try again shortly.",
            )
        else:
            messages.success(
                request,
                "Message sent successfully. Thank you for reaching out.",
            )
            return redirect(f"{reverse('pages:contact')}#contact")

    response = render(request, "contact.html", {"form": form}, status=status)
    if retry:
        response["Retry-After"] = str(retry)
    return response
