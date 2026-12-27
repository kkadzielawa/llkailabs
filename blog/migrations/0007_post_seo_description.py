from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0006_post_math_delimiters_help"),
    ]

    operations = [
        migrations.AddField(
            model_name="post",
            name="seo_description",
            field=models.CharField(
                blank=True,
                help_text=(
                    "Optional short, plain-text summary for search and social previews. "
                    "Aim for one clear sentence."
                ),
                max_length=320,
            ),
        ),
    ]
