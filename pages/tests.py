from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from blog.models import LearningSeries, LearningSeriesLesson, Post
from .forms import ContactForm
from django.urls import reverse


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    CONTACT_FORM_RECIPIENTS=["owner@example.com", "team@example.com"],
    DEFAULT_FROM_EMAIL="hello@llkailabs.com",
    SECURE_SSL_REDIRECT=False,
    CONTACT_FORM_MIN_SECONDS=0,
)
class ContactViewTests(TestCase):
    def contact_token(self):
        return ContactForm().initial["form_token"]

    def test_public_pages_render(self):
        response = self.client.get(reverse("pages:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AI Engineering from First Principles")
        self.assertContains(response, "Independent technical articles")
        self.assertContains(response, "LLK AI Labs")
        self.assertContains(response, '<link rel="canonical" href="http://localhost:8000/">')
        self.assertContains(response, '"@type": "WebSite"')

        response = self.client.get(reverse("pages:services"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AI engineering support for teams building useful systems")

        response = self.client.get(reverse("pages:contact"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Shoot me a message")
        self.assertContains(response, "Messages go directly to Konrad Kadzielawa")
        self.assertContains(response, "person behind LLK AI Labs")


    def test_robots_txt_points_to_sitemap(self):
        response = self.client.get(reverse("pages:robots_txt"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/plain")
        self.assertContains(response, "User-agent: *")
        self.assertContains(response, "Disallow: /admin/")
        self.assertContains(response, "Sitemap: http://localhost:8000/sitemap.xml")

    def test_valid_contact_submission_sends_email(self):
        response = self.client.post(
            reverse("pages:contact"),
            data={
                "name": "Ada Analyst",
                "email": "ada@example.com",
                "service": "ai-buildouts",
                "message": "I would like help planning an AI feature buildout.",
                "website": "",
                "form_token": self.contact_token(),
            },
        )

        self.assertRedirects(
            response,
            f"{reverse('pages:contact')}#contact",
            fetch_redirect_response=False,
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["owner@example.com", "team@example.com"])
        self.assertEqual(mail.outbox[0].reply_to, ["ada@example.com"])
        self.assertIn("AI buildouts for companies", mail.outbox[0].subject)

    def test_contact_form_requires_signed_token(self):
        response = self.client.post(
            reverse("pages:contact"),
            data={
                "name": "Bot",
                "email": "bot@example.com",
                "service": "",
                "message": "This message has no signed form token.",
                "website": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        self.assertContains(response, "Please review the highlighted fields and try again.")

    def test_contact_message_with_many_links_sends_no_email(self):
        response = self.client.post(
            reverse("pages:contact"),
            data={
                "name": "Promoter",
                "email": "promoter@example.com",
                "service": "",
                "message": "https://one.example https://two.example https://three.example",
                "website": "",
                "form_token": self.contact_token(),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        self.assertContains(response, "Please remove extra links")

    def test_invalid_contact_submission_sends_no_email(self):
        response = self.client.post(
            reverse("pages:contact"),
            data={
                "name": "Ada Analyst",
                "email": "ada@example.com",
                "service": "",
                "message": "Too short",
                "website": "",
                "form_token": self.contact_token(),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please review the highlighted fields")
        self.assertEqual(len(mail.outbox), 0)

    def test_honeypot_submission_sends_no_email(self):
        response = self.client.post(
            reverse("pages:contact"),
            data={
                "name": "Spam Bot",
                "email": "bot@example.com",
                "service": "",
                "message": "This looks like spam content but should not send.",
                "website": "https://spam.example.com",
                "form_token": self.contact_token(),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_delivery_failure_renders_error(self):
        with patch("pages.views.EmailMessage.send", side_effect=RuntimeError("smtp down")), self.assertLogs("pages.views", level="ERROR"):
            response = self.client.post(
                reverse("pages:contact"),
                data={
                    "name": "Ada Analyst",
                    "email": "ada@example.com",
                    "service": "ai-infrastructure",
                    "message": "I want to discuss infrastructure for an AI system.",
                    "website": "",
                    "form_token": self.contact_token(),
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "could not be delivered", status_code=503)
        messages = [message.message for message in get_messages(response.wsgi_request)]
        self.assertTrue(any("could not be delivered" in message for message in messages))


class HomePagePublicationTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(
            username="konrad",
            first_name="Konrad",
            last_name="Kadzielawa",
        )
        now = timezone.now()
        self.posts = [
            Post.objects.create(
                title=f"Technical article {index}",
                slug=f"technical-article-{index}",
                author=self.author,
                publish=now - timedelta(days=index),
                status=Post.Status.PUBLISHED,
                body=f"<p>Article body {index}</p>",
                seo_description=f"An engineering summary for article {index}.",
            )
            for index in range(3)
        ]
        self.draft = Post.objects.create(
            title="Unpublished article",
            slug="unpublished-article",
            author=self.author,
            status=Post.Status.DRAFT,
            body="<p>This draft must stay private.</p>",
        )
        self.series = LearningSeries.objects.create(
            title="LLM Systems from First Principles",
            slug="llm-systems-first-principles",
            description="A connected path through language model systems.",
            status=LearningSeries.Status.PUBLISHED,
        )
        LearningSeriesLesson.objects.create(
            series=self.series,
            post=self.posts[0],
            lesson_title="Lesson 1: Model structure",
            position=1,
        )

    def test_homepage_shows_publication_sections_and_public_content(self):
        response = self.client.get(reverse("pages:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Featured technical articles")
        self.assertContains(response, "Featured learning paths")
        self.assertContains(response, "Featured engineering projects")
        self.assertContains(response, "Recently published articles")
        self.assertContains(response, "Understand the pieces before scaling the system.")
        self.assertContains(response, "Technical article 0")
        self.assertContains(response, "Technical article 1")
        self.assertContains(response, "Technical article 2")
        self.assertContains(response, self.series.title)
        self.assertContains(response, "1 lesson")
        self.assertNotContains(response, self.draft.title)
        self.assertContains(response, "https://github.com/kkadzielawa/ml_platform")
        self.assertContains(response, "https://github.com/kkadzielawa/llkinvestresearch")
        self.assertContains(response, 'href="#learning-paths"')
        self.assertContains(response, 'href="#projects"')
