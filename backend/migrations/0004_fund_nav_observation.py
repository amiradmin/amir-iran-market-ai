from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("backend", "0003_market_daily_snapshot")]
    operations = [
        migrations.CreateModel(
            name="FundNavObservation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ins_code", models.CharField(max_length=32)),
                ("retrieved_at", models.DateTimeField()),
                ("source_url", models.URLField()),
                ("response_sha256", models.CharField(max_length=64)),
                ("session_date", models.DateField()),
                ("source_clock", models.CharField(max_length=8)),
                ("redemption", models.CharField(max_length=64)),
                ("subscription", models.CharField(max_length=64)),
            ],
            options={"indexes": [models.Index(fields=["ins_code", "-retrieved_at"], name="fund_nav_latest_idx")]},
        ),
    ]
