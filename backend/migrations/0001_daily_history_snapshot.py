from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="DailyHistorySnapshot",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ins_code", models.CharField(max_length=32)),
                ("retrieved_at", models.DateTimeField()),
                ("source_url", models.URLField()),
                ("response_sha256", models.CharField(max_length=64)),
                ("volume_unit", models.CharField(max_length=16)),
                ("bars", models.JSONField()),
            ],
            options={
                "indexes": [models.Index(fields=["ins_code", "-retrieved_at"], name="history_latest_idx")],
            },
        ),
    ]
