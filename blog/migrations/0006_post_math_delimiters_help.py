from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0005_post_authoring_help"),
    ]

    operations = [
        migrations.AlterField(
            model_name="post",
            name="body",
            field=models.TextField(
                blank=True,
                help_text=(
                    "Use Style > Python code for code blocks. Inline math: \\(x^2\\) or $x^2$; "
                    "display math: \\[x^2\\] or $$x^2$$. Escape literal dollars as \\$."
                ),
                null=True,
            ),
        ),
    ]
