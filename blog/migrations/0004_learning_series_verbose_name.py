from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0003_learning_series"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="learningseries",
            options={
                "ordering": ["title"],
                "verbose_name": "learning series",
                "verbose_name_plural": "learning series",
            },
        ),
    ]
