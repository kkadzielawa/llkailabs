from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from bs4 import BeautifulSoup

from blog.admin import duplicate_as_drafts
from blog.admin_forms import PostAdminForm
from blog.models import (
    Comment,
    LearningSeries,
    LearningSeriesLesson,
    Post,
    PostCategory,
    PostReference,
    PostTag,
)
from blog.forms import CommentForm
from courses.models import Category, Course


@override_settings(SECURE_SSL_REDIRECT=False, COMMENT_FORM_MIN_SECONDS=0)
class BlogModelAndViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.author = user_model.objects.create_user(
            username="kkadzielawa",
            email="konrad@example.com",
            password="testpass123",
        )
        cls.published_post = Post.objects.create(
            title="Published Analytics Post",
            slug="published-analytics-post",
            author=cls.author,
            body="Useful published content for analytics leaders.",
            status=Post.Status.PUBLISHED,
            publish=timezone.now(),
        )
        cls.draft_post = Post.objects.create(
            title="Draft Analytics Post",
            slug="draft-analytics-post",
            author=cls.author,
            body="Draft content should stay private.",
            status=Post.Status.DRAFT,
            publish=timezone.now(),
        )
        cls.active_comment = Comment.objects.create(
            post=cls.published_post,
            name="Active Commenter",
            email="reader@example.com",
            body="First active comment",
            active=True,
        )
        cls.inactive_comment = Comment.objects.create(
            post=cls.published_post,
            name="Inactive Commenter",
            email="reader2@example.com",
            body="Second hidden comment",
            active=False,
        )
        cls.category = Category.objects.create(name="SQL", slug="sql")
        cls.available_course = Course.objects.create(
            category=cls.category,
            name="SQL for Analysts",
            slug="sql-for-analysts",
            description="Learn SQL in a practical way.",
            price=Decimal("49.00"),
            available=True,
        )
        cls.unavailable_course = Course.objects.create(
            category=cls.category,
            name="Archived SQL Course",
            slug="archived-sql-course",
            description="No longer available.",
            price=Decimal("49.00"),
            available=False,
        )

    def test_published_manager_only_returns_published_posts(self):
        self.assertQuerySetEqual(
            Post.published.values_list("slug", flat=True),
            ["published-analytics-post"],
            transform=lambda value: value,
        )

    def test_post_absolute_url_keeps_date_slug_shape(self):
        absolute_url = self.published_post.get_absolute_url()
        self.assertIn("/blog/", absolute_url)
        self.assertIn("/published-analytics-post/", absolute_url)

    def test_public_author_display_uses_full_name_for_site_owner(self):
        self.assertEqual(self.published_post.author_display_name, "Konrad Kadzielawa")

        response = self.client.get(reverse("blog:post_list"))
        self.assertContains(response, "By Konrad Kadzielawa")
        self.assertNotContains(response, "By kkadzielawa")

        response = self.client.get(self.published_post.get_absolute_url())
        page = BeautifulSoup(response.content, "html.parser")
        metadata = page.select_one(".article-meta-grid")
        self.assertIsNotNone(metadata)
        self.assertEqual(metadata.select_one("dt").get_text(strip=True), "Author")
        self.assertIn("Konrad Kadzielawa", metadata.get_text(" ", strip=True))
        self.assertNotIn("kkadzielawa", metadata.get_text(" ", strip=True))

    def test_comment_ordering_and_active_visibility(self):
        comments = list(self.published_post.comments.order_by("created"))
        self.assertEqual(comments[0], self.active_comment)

        response = self.client.get(self.published_post.get_absolute_url())
        self.assertContains(response, "First active comment")
        self.assertNotContains(response, "Second hidden comment")
        self.assertContains(response, 'class="comment-textarea"')
        self.assertContains(response, "Spam protection is enabled")

    def test_comment_requires_name_before_saving(self):
        comment_count = Comment.objects.count()

        response = self.client.post(
            reverse("blog:post_comment", args=[self.published_post.id]),
            data={
                "name": "",
                "email": "reader@example.com",
                "body": "This comment has no name.",
                "form_token": CommentForm().initial["form_token"],
                "company_website": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Comment.objects.count(), comment_count)
        self.assertContains(response, "This field is required")

    def test_new_comments_are_pending_moderation(self):
        response = self.client.post(
            reverse("blog:post_comment", args=[self.published_post.id]),
            data={
                "name": "Thoughtful Reader",
                "email": "reader3@example.com",
                "body": "A useful question about this implementation.",
                "form_token": CommentForm().initial["form_token"],
                "company_website": "",
            },
        )

        self.assertRedirects(response, f"{self.published_post.get_absolute_url()}#comments", fetch_redirect_response=False)
        response = self.client.get(self.published_post.get_absolute_url())
        pending = Comment.objects.get(name="Thoughtful Reader")
        self.assertFalse(pending.active)
        self.assertContains(response, "submitted for review")
        self.assertNotContains(
            response,
            'class="card-copy">A useful question about this implementation.',
        )

    def test_comment_with_many_links_is_rejected(self):
        response = self.client.post(
            reverse("blog:post_comment", args=[self.published_post.id]),
            data={
                "name": "Promoter",
                "email": "promoter@example.com",
                "body": "Buy https://one.example https://two.example https://three.example",
                "form_token": CommentForm().initial["form_token"],
                "company_website": "",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please remove extra links")
        self.assertFalse(Comment.objects.filter(name="Promoter").exists())

    def test_comment_honeypot_blocks_spam_without_saving(self):
        comment_count = Comment.objects.count()

        response = self.client.post(
            reverse("blog:post_comment", args=[self.published_post.id]),
            data={
                "name": "Spam Bot",
                "email": "bot@example.com",
                "body": "Buy spam links now.",
                "form_token": CommentForm().initial["form_token"],
                "company_website": "https://spam.example.com",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Comment.objects.count(), comment_count)

    def test_authenticated_user_without_email_can_comment_with_entered_email(self):
        self.author.email = ""
        self.author.save(update_fields=["email"])
        self.client.force_login(self.author)

        response = self.client.get(self.published_post.get_absolute_url())
        self.assertContains(response, 'name="email"')

        response = self.client.post(
            reverse("blog:post_comment", args=[self.published_post.id]),
            data={
                "email": "reader@example.com",
                "body": "This authenticated comment should appear.",
                "form_token": CommentForm().initial["form_token"],
                "company_website": "",
            },
        )

        self.assertRedirects(response, f"{self.published_post.get_absolute_url()}#comments", fetch_redirect_response=False)
        response = self.client.get(self.published_post.get_absolute_url())
        self.assertContains(response, "Your comment has been submitted for review")
        self.assertContains(response, "Konrad Kadzielawa")
        self.assertNotContains(response, 'class="card-copy">This authenticated comment should appear.')
        self.assertTrue(
            Comment.objects.filter(
                post=self.published_post,
                name="Konrad Kadzielawa",
                email="reader@example.com",
                body="This authenticated comment should appear.",
                active=False,
            ).exists()
        )

    def test_blog_list_gracefully_handles_invalid_pagination(self):
        response = self.client.get(reverse("blog:post_list"), {"page": "invalid"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Published Analytics Post")

    def test_comments_require_their_own_signed_token(self):
        from pages.forms import ContactForm

        for token in ["", ContactForm().initial["form_token"]]:
            response = self.client.post(
                reverse("blog:post_comment", args=[self.published_post.id]),
                {"name": "Reader", "email": "reader@example.com", "body": "A thoughtful comment.", "form_token": token},
            )
            self.assertContains(response, "submit this form again")
        self.assertFalse(Comment.objects.filter(name="Reader").exists())

    def test_comment_length_is_bounded(self):
        response = self.client.post(
            reverse("blog:post_comment", args=[self.published_post.id]),
            {"name": "Reader", "email": "reader@example.com", "body": "x" * 3001, "form_token": CommentForm().initial["form_token"]},
        )
        self.assertContains(response, "at most 3000 characters")
        self.assertFalse(Comment.objects.filter(name="Reader").exists())

    def test_comment_replay_and_ip_spoofing_are_blocked(self):
        payload = {"name": "Reader", "email": "reader@example.com", "body": "A thoughtful comment.", "form_token": CommentForm().initial["form_token"]}
        endpoint = reverse("blog:post_comment", args=[self.published_post.id])
        self.assertEqual(self.client.post(endpoint, payload).status_code, 302)
        self.assertEqual(self.client.post(endpoint, payload).status_code, 409)
        for attempt in range(3):
            payload["form_token"] = CommentForm().initial["form_token"]
            payload["email"] = f"reader{attempt}@example.com"
            response = self.client.post(endpoint, payload, HTTP_X_FORWARDED_FOR=f"198.51.100.{attempt}")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(Comment.objects.filter(name="Reader").count(), 2)

    def test_blog_detail_hides_draft_posts(self):
        response = self.client.get(
            reverse(
                "blog:post_detail",
                args=[
                    self.draft_post.publish.year,
                    self.draft_post.publish.month,
                    self.draft_post.publish.day,
                    self.draft_post.slug,
                ],
            )
        )
        self.assertEqual(response.status_code, 404)

    def test_future_published_post_is_not_public_or_indexed(self):
        scheduled_post = Post.objects.create(
            title="Scheduled article",
            slug="scheduled-article",
            author=self.author,
            body="<p>This must remain unpublished until its date.</p>",
            status=Post.Status.PUBLISHED,
            publish=timezone.now() + timedelta(days=2),
        )

        self.assertFalse(Post.published.filter(pk=scheduled_post.pk).exists())
        self.assertNotContains(self.client.get(reverse("blog:post_list")), scheduled_post.title)
        response = self.client.get(
            reverse(
                "blog:post_detail",
                args=[
                    scheduled_post.publish.year,
                    scheduled_post.publish.month,
                    scheduled_post.publish.day,
                    scheduled_post.slug,
                ],
            )
        )
        self.assertEqual(response.status_code, 404)

        sitemap = self.client.get(reverse("django.contrib.sitemaps.views.sitemap"))
        self.assertNotIn(scheduled_post.slug, sitemap.content.decode())

    def test_learning_path_links_filter_scheduled_lessons_and_keep_lesson_order(self):
        series = LearningSeries.objects.create(
            title="Published learning path",
            slug="published-learning-path",
            status=LearningSeries.Status.PUBLISHED,
        )
        first = Post.objects.create(
            title="First lesson article",
            slug="first-lesson-article",
            author=self.author,
            body="<p>First lesson body.</p>",
            status=Post.Status.PUBLISHED,
            publish=timezone.now() - timedelta(days=1),
        )
        scheduled = Post.objects.create(
            title="Scheduled lesson article",
            slug="scheduled-lesson-article",
            author=self.author,
            body="<p>Future lesson body.</p>",
            status=Post.Status.PUBLISHED,
            publish=timezone.now() + timedelta(days=1),
        )
        LearningSeriesLesson.objects.create(
            series=series,
            post=self.published_post,
            lesson_title="Lesson 2",
            position=2,
        )
        LearningSeriesLesson.objects.create(
            series=series,
            post=first,
            lesson_title="Lesson 1",
            position=1,
        )
        LearningSeriesLesson.objects.create(
            series=series,
            post=scheduled,
            lesson_title="Lesson 3",
            position=3,
        )

        response = self.client.get(series.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        page = BeautifulSoup(response.content, "html.parser")
        lesson_titles = [
            heading.get_text(strip=True)
            for heading in page.select(".signal-card-blog h2")
        ]
        self.assertEqual(lesson_titles, ["Lesson 1", "Lesson 2"])
        self.assertNotContains(response, scheduled.title)
        for post in (first, self.published_post):
            self.assertEqual(self.client.get(post.get_absolute_url()).status_code, 200)

    def test_sitemap_only_lists_public_records(self):
        response = self.client.get(reverse("django.contrib.sitemaps.views.sitemap"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn(self.published_post.get_absolute_url(), content)
        self.assertNotIn(self.draft_post.slug, content)
        self.assertIn(self.available_course.get_absolute_url(), content)
        self.assertNotIn(self.unavailable_course.slug, content)


@override_settings(SECURE_SSL_REDIRECT=False)
class TechnicalArticleRenderingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.author = user_model.objects.create_user(
            username="technical-author",
            first_name="Technical",
            last_name="Author",
        )
        cls.body = r"""
            <h2>Model and objective</h2>
            <h3>Loss function</h3>
            <p>Inline <code>loss_fn</code>, inline math \(L(\theta)\), and escaped dollars \$5.</p>
            <p>TeX URL filtering: \(\href{javascript:alert(1)}{unsafe link}\); style filtering: \(\style{position:fixed}{unsafe style}\).</p>
            <div class="math-display">\begin{equation}L = -\sum_i y_i \log p_i\end{equation}</div>
            <pre class="language-python"><code class="language-python">def loss(logits, labels):
    return cross_entropy(logits, labels)</code></pre>
            <pre class="language-javascript"><code class="language-javascript">const result = model(input);</code></pre>
            <pre class="language-typescript"><code class="language-typescript">type Result = { ok: boolean };</code></pre>
            <pre class="language-sql"><code class="language-sql">SELECT COUNT(*) FROM events;</code></pre>
            <pre class="language-bash"><code class="language-bash">python manage.py migrate</code></pre>
            <pre class="language-powershell"><code class="language-powershell">Get-ChildItem</code></pre>
            <pre class="language-json"><code class="language-json">{"enabled": true}</code></pre>
            <pre class="language-yaml"><code class="language-yaml">enabled: true</code></pre>
            <table>
              <thead><tr><th scope="col">Stage</th><th scope="col">Purpose</th></tr></thead>
              <tbody><tr><td>Train</td><td>Fit parameters</td></tr></tbody>
            </table>
            <ul><li>Unordered finding</li></ul>
            <ol><li>Ordered procedure</li></ol>
            <blockquote><p>Measure each trade-off before adding complexity.</p></blockquote>
            <aside class="callout callout-info" aria-label="Information"><p>Information callout.</p></aside>
            <aside class="callout callout-warning" aria-label="Warning"><p>Warning callout.</p></aside>
            <aside class="callout callout-note" aria-label="Note"><p>Note callout.</p></aside>
            <figure>
              <img src="/media/diagrams/architecture.svg" alt="Request path from client through retrieval to model response">
              <figcaption>Figure 1. Request and retrieval path.</figcaption>
            </figure>
            <pre class="language-mermaid"><code class="language-mermaid">flowchart LR
              A[Question] --> B[Retrieve]
              B --> C[Generate]</code></pre>
            <p>A cited statement <a id="fnref-1" href="#fn-1" role="doc-noteref">[1]</a>.</p>
            <section class="footnotes" aria-label="Footnotes">
              <ol><li id="fn-1">Supporting explanation. <a href="#fnref-1" role="doc-backlink" aria-label="Back to footnote reference">↩</a></li></ol>
            </section>
            <p><a href="https://example.org/reference">External reference</a>.</p>
            <p onclick="alert('event handler')" style="position:fixed">Safe paragraph after attributes are removed.</p>
            <img src="/media/diagrams/unsafe.svg" alt="Unsafe event handler" onerror="alert('image')">
            <img src="javascript:alert('image')" alt="Unsafe URL">
            <a href="javascript:alert('link')">Unsafe link</a>
            <svg onload="alert('svg')"><script>alert('svg')</script><path d="M0 0"></path></svg>
            <iframe src="https://example.org/frame">Frame content</iframe>
            <script>alert('script')</script>
        """
        cls.post = Post.objects.create(
            title="Technical article rendering",
            slug="technical-article-rendering",
            author=cls.author,
            publish=timezone.now() - timedelta(days=10),
            status=Post.Status.PUBLISHED,
            body=cls.body,
            seo_description="A rendering fixture covering technical article content.",
            abstract="An article summary shown near the title.",
            difficulty=Post.Difficulty.INTERMEDIATE,
            prerequisites="Linear algebra\nBasic Python",
            github_source_url="https://github.com/example/model-objective",
        )
        cls.category = PostCategory.objects.create(name="Machine Learning")
        cls.tag = PostTag.objects.create(name="Optimization")
        cls.post.categories.add(cls.category)
        cls.post.tags.add(cls.tag)
        cls.series = LearningSeries.objects.create(
            title="LLM Engineering Foundations",
            slug="llm-engineering-foundations",
            status=LearningSeries.Status.PUBLISHED,
        )
        LearningSeriesLesson.objects.create(
            series=cls.series,
            post=cls.post,
            lesson_title="Loss functions",
            position=2,
        )
        cls.reference = PostReference.objects.create(
            post=cls.post,
            position=1,
            label="Optimization overview",
            citation="A technical reference for the objective function.",
            url="https://example.org/optimization",
        )
        cls.previous_post = Post.objects.create(
            title="Previous technical article",
            slug="previous-technical-article",
            author=cls.author,
            publish=cls.post.publish - timedelta(days=10),
            status=Post.Status.PUBLISHED,
        )
        cls.next_post = Post.objects.create(
            title="Next technical article",
            slug="next-technical-article",
            author=cls.author,
            publish=cls.post.publish + timedelta(days=1),
            status=Post.Status.PUBLISHED,
        )
        cls.related_post = Post.objects.create(
            title="Related technical article",
            slug="related-technical-article",
            author=cls.author,
            publish=cls.post.publish + timedelta(days=2),
            status=Post.Status.PUBLISHED,
        )
        cls.draft_related_post = Post.objects.create(
            title="Draft related article",
            slug="draft-related-article",
            author=cls.author,
            publish=cls.post.publish + timedelta(days=3),
            status=Post.Status.DRAFT,
        )
        cls.post.related_articles.add(cls.related_post, cls.draft_related_post)

    def test_article_rich_content_is_rendered_in_server_html(self):
        response = self.client.get(self.post.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        page = BeautifulSoup(response.content, "html.parser")
        article = page.select_one(".rich-copy")
        self.assertIsNotNone(article)
        self.assertIsNotNone(article.find("h2", string="Model and objective"))
        self.assertIsNotNone(article.find("h3", string="Loss function"))
        self.assertEqual(article.find("code").get_text(), "loss_fn")
        for language in (
            "python",
            "javascript",
            "typescript",
            "sql",
            "bash",
            "powershell",
            "json",
            "yaml",
            "mermaid",
        ):
            self.assertIsNotNone(article.select_one(f"pre.language-{language} code"))
        self.assertIsNotNone(article.find("table"))
        self.assertIsNotNone(article.select_one("ul > li"))
        self.assertIsNotNone(article.select_one("ol > li"))
        self.assertIsNotNone(article.find("blockquote"))
        for callout in ("info", "warning", "note"):
            self.assertIsNotNone(article.select_one(f".callout-{callout}"))
        self.assertEqual(article.select_one(".callout-info")["aria-label"], "Information")
        self.assertEqual(
            article.select_one("figure img")["alt"],
            "Request path from client through retrieval to model response",
        )
        self.assertEqual(article.select_one("figure figcaption").get_text(strip=True), "Figure 1. Request and retrieval path.")
        self.assertEqual(article.select_one("#fnref-1")["href"], "#fn-1")
        self.assertEqual(article.select_one("#fn-1 a")["href"], "#fnref-1")
        self.assertEqual(
            article.select_one('a[href="https://example.org/reference"]')["rel"],
            ["noopener", "noreferrer"],
        )
        self.assertIn(r"\begin{equation}", article.get_text())
        self.assertIn(r"\(L(\theta)\)", article.get_text())
        self.assertIn(r"\href{javascript:alert(1)}", article.get_text())
        self.assertIn("flowchart LR", article.get_text())
        self.assertContains(response, 'tags: "ams"')
        self.assertContains(response, 'load: ["ui/safe"]')
        self.assertContains(response, "javascript: false")

        toc = page.select_one("nav.article-toc")
        self.assertIsNotNone(toc)
        section_link = toc.select_one('a[href="#model-and-objective"]')
        self.assertIsNotNone(section_link)
        self.assertEqual(article.select_one("h2#model-and-objective").get_text(), "Model and objective")
        self.assertIsNotNone(toc.select_one('a[href="#article-references"]'))
        self.assertContains(response, "An article summary shown near the title.")
        self.assertContains(response, "Intermediate")
        self.assertContains(response, "Linear algebra")
        self.assertContains(response, "Basic Python")
        self.assertContains(response, "1 min read")
        self.assertContains(response, "Lesson 2")
        self.assertContains(response, "LLM Engineering Foundations")
        self.assertContains(response, "Machine Learning")
        self.assertContains(response, "Optimization")
        self.assertContains(response, "https://github.com/example/model-objective")
        self.assertContains(response, "Optimization overview")
        reference_link = page.select_one('#article-references a[href="https://example.org/optimization"]')
        self.assertIsNotNone(reference_link)
        self.assertEqual(reference_link["rel"], ["noopener", "noreferrer"])
        self.assertContains(response, self.previous_post.get_absolute_url())
        self.assertContains(response, self.next_post.get_absolute_url())
        self.assertContains(response, self.related_post.get_absolute_url())
        self.assertNotContains(response, self.draft_related_post.get_absolute_url())

    def test_legacy_article_without_optional_metadata_still_renders(self):
        legacy_post = Post.objects.create(
            title="Legacy article",
            slug="legacy-article",
            author=self.author,
            publish=timezone.now(),
            status=Post.Status.PUBLISHED,
            body="<p>Existing article body without section headings.</p>",
        )

        response = self.client.get(legacy_post.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Existing article body without section headings.")
        self.assertNotContains(response, 'aria-labelledby="article-toc-title"')
        self.assertNotContains(response, "GitHub repository")
        self.assertNotContains(response, "Difficulty")

    def test_unsafe_article_markup_is_removed_from_detail_and_preview(self):
        response = self.client.get(self.post.get_absolute_url())
        page = BeautifulSoup(response.content, "html.parser")
        article = page.select_one(".rich-copy")

        self.assertIsNone(article.find("script"))
        self.assertIsNone(article.find("iframe"))
        self.assertIsNone(article.find("svg"))
        self.assertNotIn("onclick", str(article))
        self.assertNotIn("onerror", str(article))
        self.assertFalse(
            any(
                value.lower().startswith(("javascript:", "data:"))
                for element in article.select("[href], [src]")
                for value in (element.get("href", ""), element.get("src", ""))
            )
        )
        self.assertFalse(article.select("[style]"))

        response = self.client.get(reverse("blog:post_list"))
        page = BeautifulSoup(response.content, "html.parser")
        previews = page.select(".blog-post-preview")
        self.assertTrue(previews)
        for preview in previews:
            self.assertIsNone(preview.select_one('[href^="javascript:"], [src^="javascript:"]'))
            self.assertNotIn("onerror", str(preview))

    def test_article_archive_excerpt_does_not_cut_or_show_rich_markup(self):
        post = Post.objects.create(
            title="Archive excerpt rendering",
            slug="archive-excerpt-rendering",
            author=self.author,
            publish=timezone.now(),
            status=Post.Status.PUBLISHED,
            body=r"""
                <p>Start with the input representation before tracing the model behavior.</p>
                <pre class="language-python"><code class="language-python">class Node(self):
    return "implementation only"</code></pre>
                <p>The output follows from the objective \(L(\theta)\) and the measured state.</p>
                <div>$$x^2 + y^2 = z^2$$</div>
                <table><tr><td>Hidden table cell</td></tr></table>
            """,
        )

        response = self.client.get(reverse("blog:post_list"))

        self.assertEqual(response.status_code, 200)
        page = BeautifulSoup(response.content, "html.parser")
        card = page.select_one(f'a[href="{post.get_absolute_url()}"]')
        self.assertIsNotNone(card)
        excerpt = card.find_parent("article").select_one(".blog-post-preview")
        self.assertIsNotNone(excerpt)
        self.assertIn("Start with the input representation", excerpt.get_text(" ", strip=True))
        self.assertIn("The output follows from the objective", excerpt.get_text(" ", strip=True))
        self.assertNotIn("class Node(self)", excerpt.get_text(" ", strip=True))
        self.assertNotIn("implementation only", excerpt.get_text(" ", strip=True))
        self.assertNotIn("Hidden table cell", excerpt.get_text(" ", strip=True))
        self.assertNotIn("L(\\theta)", excerpt.get_text(" ", strip=True))
        self.assertNotIn("$$", excerpt.get_text(" ", strip=True))
        self.assertIsNone(excerpt.find("pre"))
        self.assertIsNone(excerpt.find("table"))

    def test_rich_content_enhancements_keep_mermaid_in_strict_mode(self):
        script_path = Path(settings.BASE_DIR) / "static" / "js" / "blog-rich-content.js"
        script = script_path.read_text(encoding="utf-8")

        self.assertIn('securityLevel: "strict"', script)
        self.assertIn("isBlockedSource", script)
        self.assertIn("source.length > 10000", script)
        self.assertIn("navigator.clipboard.writeText", script)


@override_settings(SECURE_SSL_REDIRECT=False)
class ArticlePublishingAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.author = user_model.objects.create_user(
            username="publishing-author",
            first_name="Publishing",
            last_name="Author",
        )
        cls.admin_user = user_model.objects.create_superuser(
            username="publishing-admin",
            email="publishing-admin@example.com",
            password="test-password-123",
        )

    def test_admin_preview_uses_public_rendering_and_is_noindex(self):
        draft = Post.objects.create(
            title="Private draft preview",
            slug="private-draft-preview",
            author=self.author,
            publish=timezone.now(),
            status=Post.Status.DRAFT,
            body="<h2>Draft section</h2><p>Visible in staff preview.</p>",
        )
        preview_url = reverse("admin:blog_post_preview", args=[draft.pk])

        self.assertEqual(self.client.get(preview_url).status_code, 302)
        public_url = reverse(
            "blog:post_detail",
            args=[draft.publish.year, draft.publish.month, draft.publish.day, draft.slug],
        )
        self.assertEqual(self.client.get(public_url).status_code, 404)

        self.client.force_login(self.admin_user)
        response = self.client.get(preview_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow, noarchive")
        self.assertContains(response, 'name="robots" content="noindex, nofollow"')
        self.assertContains(response, "Staff preview")
        self.assertContains(response, "Visible in staff preview.")
        self.assertNotContains(response, "Add a comment")

    def test_published_admin_preview_matches_public_article_body(self):
        published = Post.objects.create(
            title="Preview and public parity",
            slug="preview-and-public-parity",
            author=self.author,
            publish=timezone.now() - timedelta(minutes=1),
            status=Post.Status.PUBLISHED,
            abstract="A short technical summary.",
            body=(
                "<h2>Server rendered section</h2>"
                "<p>Read the equation \\(x^2\\) alongside this Python example.</p>"
                '<pre class="language-python"><code class="language-python">x = 2</code></pre>'
            ),
        )
        self.client.force_login(self.admin_user)

        public_response = self.client.get(published.get_absolute_url())
        preview_response = self.client.get(
            reverse("admin:blog_post_preview", args=[published.pk])
        )

        self.assertEqual(public_response.status_code, 200)
        self.assertEqual(preview_response.status_code, 200)
        public_article = BeautifulSoup(public_response.content, "html.parser").select_one(
            ".article-body"
        )
        preview_article = BeautifulSoup(preview_response.content, "html.parser").select_one(
            ".article-body"
        )
        self.assertEqual(str(public_article), str(preview_article))
        self.assertIn("x^2", public_article.get_text())
        self.assertIsNotNone(public_article.select_one("pre.language-python code"))

    def test_admin_form_exposes_editor_markdown_import_and_preview_link(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("admin:blog_post_add"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="id_body"')
        self.assertContains(response, 'id="id_markdown_file"')
        self.assertContains(response, 'id="id_confirm_markdown_replace"')
        self.assertContains(response, "Save the article to preview it.")
        self.assertContains(response, "blog/js/admin-article.js")

    def test_publishing_requires_body_but_empty_drafts_are_valid(self):
        common_data = {
            "title": "Article validation",
            "slug": "article-validation",
            "author": self.author.pk,
            "publish": timezone.now().strftime("%Y-%m-%d %H:%M:%S"),
            "body": "",
        }

        draft_form = PostAdminForm(data={**common_data, "status": Post.Status.DRAFT})
        self.assertTrue(draft_form.is_valid(), draft_form.errors)

        published_form = PostAdminForm(
            data={**common_data, "status": Post.Status.PUBLISHED}
        )
        self.assertFalse(published_form.is_valid())
        self.assertIn("body", published_form.errors)

        script_only_form = PostAdminForm(
            data={
                **common_data,
                "status": Post.Status.PUBLISHED,
                "body": "<script>alert('not visible after sanitization')</script>",
            }
        )
        self.assertFalse(script_only_form.is_valid())
        self.assertIn("body", script_only_form.errors)

    def test_markdown_import_supports_code_math_tables_and_replacement_confirmation(self):
        source = r"""# Admin import fixture

## Objective

Inline math \(L(\theta)\) and inline `loss_fn`.

$$\sum_{i=1}^{n} x_i$$

```python
print("hello")
```

| Name | Value |
| --- | --- |
| alpha | 1 |
"""
        upload = SimpleUploadedFile("article.md", source.encode("utf-8"))
        form = PostAdminForm(
            data={
                "title": "Markdown import",
                "slug": "markdown-import",
                "author": self.author.pk,
                "publish": timezone.now().strftime("%Y-%m-%d %H:%M:%S"),
                "status": Post.Status.DRAFT,
                "body": "",
            },
            files={"markdown_file": upload},
        )

        self.assertTrue(form.is_valid(), form.errors)
        imported_post = form.save()
        self.assertIn("<h2>Admin import fixture</h2>", imported_post.body)
        self.assertIn(r"\(L(\theta)\)", imported_post.body)
        self.assertIn(r"$$\sum_{i=1}^{n} x_i$$", imported_post.body)
        self.assertIn('class="language-python"', imported_post.body)
        self.assertIn("<table>", imported_post.body)

        existing = Post.objects.create(
            title="Existing body",
            slug="existing-body",
            author=self.author,
            publish=timezone.now(),
            status=Post.Status.DRAFT,
            body="<p>Keep this unsaved content.</p>",
        )
        replacement = SimpleUploadedFile("replacement.md", b"New Markdown body.")
        replacement_data = {
            "title": existing.title,
            "slug": existing.slug,
            "author": self.author.pk,
            "publish": existing.publish.strftime("%Y-%m-%d %H:%M:%S"),
            "status": Post.Status.DRAFT,
            "body": existing.body,
        }
        unconfirmed_form = PostAdminForm(
            data=replacement_data,
            files={"markdown_file": replacement},
            instance=existing,
        )
        self.assertFalse(unconfirmed_form.is_valid())
        self.assertIn("confirm_markdown_replace", unconfirmed_form.errors)

    def test_duplicate_action_creates_a_draft_copy_and_keeps_article_metadata(self):
        source = Post.objects.create(
            title="Duplicate source",
            slug="duplicate-source",
            author=self.author,
            publish=timezone.now(),
            status=Post.Status.PUBLISHED,
            body="<h2>Section</h2><p>Body</p>",
            abstract="Summary",
            seo_title="Search title",
            seo_description="Search description",
            github_repository_url="https://github.com/example/repository",
        )
        category = PostCategory.objects.create(name="Engineering")
        tag = PostTag.objects.create(name="Systems")
        source.categories.add(category)
        source.tags.add(tag)
        PostReference.objects.create(
            post=source,
            position=1,
            label="Reference",
            url="https://example.org/reference",
        )
        modeladmin = Mock()
        request = RequestFactory().post("/admin/blog/post/")

        duplicate_as_drafts(modeladmin, request, Post.objects.filter(pk=source.pk))

        duplicate = Post.objects.get(title="Duplicate source (copy)")
        self.assertEqual(duplicate.status, Post.Status.DRAFT)
        self.assertEqual(duplicate.body, source.body)
        self.assertEqual(duplicate.abstract, source.abstract)
        self.assertEqual(duplicate.seo_title, source.seo_title)
        self.assertEqual(list(duplicate.categories.all()), [category])
        self.assertEqual(list(duplicate.tags.all()), [tag])
        self.assertEqual(duplicate.references.count(), 1)
        self.assertFalse(duplicate.series_lessons.exists())
