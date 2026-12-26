from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0004_learning_series_verbose_name"),
    ]

    operations = [
        migrations.AlterField(
            model_name="post",
            name="body",
            field=models.TextField(
                blank=True,
                help_text=(
                    "Use Style > Python code for code blocks. Inline math: \\(x^2\\); "
                    "display math: \\[x^2\\] or $$x^2$$. Math renders on the article page."
                ),
                null=True,
            ),
        ),
    ]
