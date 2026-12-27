from django.db import migrations, models


PRIMARY_TECHNICAL_DOMAINS = (
    "LLM Internals from First Principles",
    "LLM Training and Fine-Tuning",
    "Retrieval-Augmented Generation",
    "Agentic AI Systems Engineering",
    "Production AI Platforms and Distributed Systems",
    "Classical Machine Learning and Applied Mathematics",
)


def seed_primary_domains(apps, schema_editor):
    PostCategory = apps.get_model("blog", "PostCategory")
    for name in PRIMARY_TECHNICAL_DOMAINS:
        PostCategory.objects.using(schema_editor.connection.alias).get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0010_post_github_repository_url_post_seo_title"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="learningseries",
            options={
                "ordering": ["title"],
                "verbose_name": "learning path",
                "verbose_name_plural": "learning paths",
            },
        ),
        migrations.AlterModelOptions(
            name="learningserieslesson",
            options={
                "ordering": ["position", "pk"],
                "verbose_name": "learning path lesson",
                "verbose_name_plural": "learning path lessons",
            },
        ),
        migrations.AddField(
            model_name="learningseries",
            name="difficulty",
            field=models.CharField(
                blank=True,
                choices=[
                    ("beginner", "Beginner"),
                    ("intermediate", "Intermediate"),
                    ("advanced", "Advanced"),
                ],
                help_text="Optional expected level for the learning path.",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="learningseries",
            name="github_repository_url",
            field=models.URLField(
                blank=True,
                help_text="Optional companion repository for the full learning path.",
                max_length=500,
            ),
        ),
        migrations.AddField(
            model_name="learningseries",
            name="learning_objectives",
            field=models.TextField(
                blank=True,
                help_text=(
                    "One objective per line. These describe what learners should be able to do."
                ),
            ),
        ),
        migrations.AddField(
            model_name="learningseries",
            name="prerequisites",
            field=models.TextField(
                blank=True,
                help_text=(
                    "One prerequisite per line. Leave empty when the path has no prerequisites."
                ),
            ),
        ),
        migrations.AlterField(
            model_name="post",
            name="categories",
            field=models.ManyToManyField(
                blank=True,
                help_text=(
                    "Choose broad technical domains. Categories describe the main subject area."
                ),
                related_name="posts",
                to="blog.postcategory",
            ),
        ),
        migrations.AlterField(
            model_name="post",
            name="tags",
            field=models.ManyToManyField(
                blank=True,
                help_text=(
                    "Choose specific technologies, methods, and concepts covered by the article."
                ),
                related_name="posts",
                to="blog.posttag",
            ),
        ),
        migrations.AlterField(
            model_name="postcategory",
            name="name",
            field=models.CharField(
                help_text=(
                    "A broad technical domain, such as Retrieval-Augmented Generation."
                ),
                max_length=100,
                unique=True,
            ),
        ),
        migrations.AlterField(
            model_name="posttag",
            name="name",
            field=models.CharField(
                help_text=(
                    "A specific technology or concept, such as vector search or LoRA."
                ),
                max_length=100,
                unique=True,
            ),
        ),
        migrations.RunPython(seed_primary_domains, migrations.RunPython.noop),
    ]
