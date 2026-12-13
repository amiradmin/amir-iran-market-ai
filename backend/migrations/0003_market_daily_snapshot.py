from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("backend", "0002_paperportfolio_tradingsignal_signaloutcome_and_more")]
    operations = [
        migrations.CreateModel(
            name="MarketDailySnapshot",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("session_date", models.DateField()),
                ("retrieved_at", models.DateTimeField()),
                ("source_url", models.URLField()),
                ("response_sha256", models.CharField(max_length=64)),
                ("anchor_codes", models.JSONField()),
                ("bars", models.JSONField()),
            ],
            options={
                "indexes": [models.Index(fields=["session_date", "-retrieved_at"], name="market_daily_latest_idx")],
            },
        ),
    ]
