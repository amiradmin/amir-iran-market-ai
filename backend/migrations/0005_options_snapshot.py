from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("backend", "0004_fund_nav_observation")]
    operations = [
        migrations.CreateModel(
            name="OptionsSnapshot",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("retrieved_at", models.DateTimeField(unique=True)),
                ("source_url", models.URLField()),
                ("response_sha256", models.CharField(max_length=64)),
                ("rejected", models.PositiveIntegerField()),
                ("rows", models.JSONField()),
            ],
            options={"ordering": ["-retrieved_at"]},
        ),
    ]
