from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from django.utils import timezone
from .models import LearningSeries, Post
from courses.models import Category, Course


class CategorySitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.6
    protocol = "https"

    def items(self):
        return Category.objects.filter(courses__available=True).distinct()


class PostSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.9
    protocol = "https"

    def items(self):
        return Post.published.all()

    def lastmod(self, obj):
        return obj.updated


class LearningSeriesSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8
    protocol = "https"

    def items(self):
        return LearningSeries.objects.filter(
            status=LearningSeries.Status.PUBLISHED,
            lessons__post__status=Post.Status.PUBLISHED,
            lessons__post__publish__lte=timezone.now(),
        ).distinct()

    def lastmod(self, obj):
        return obj.updated


class CourseSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.8
    protocol = "https"

    def items(self):
        return Course.objects.filter(available=True)

    def lastmod(self, obj):
        return obj.updated


class StaticSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.7
    protocol = "https"

    def items(self):
        return [
            "pages:home",
            "pages:about",
            "pages:projects",
            "pages:learning_paths",
            "pages:services",
            "pages:contact",
            "blog:post_list",
            "courses:course_list",
        ]

    def location(self, item):
        return reverse(item)
