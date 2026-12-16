from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("backend","0006_options_underlying_observations")]
    operations=[migrations.CreateModel(name="OptionsKalmanForecast",fields=[
        ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
        ("ins_code",models.CharField(max_length=32)),("version",models.CharField(max_length=40)),
        ("origin_session",models.DateField()),("horizon",models.PositiveSmallIntegerField()),
        ("created_at",models.DateTimeField()),("origin_close",models.FloatField()),("predicted_close",models.FloatField()),
        ("outcome_session",models.DateField(null=True)),("actual_close",models.FloatField(null=True)),
        ("evaluated_at",models.DateTimeField(null=True)),("state",models.CharField(default="PENDING",max_length=24)),
        ("reason",models.CharField(default="",max_length=64)),
        ("origin_snapshot",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="kalman_origins",to="backend.dailyhistorysnapshot")),
        ("outcome_snapshot",models.ForeignKey(null=True,on_delete=django.db.models.deletion.PROTECT,related_name="kalman_outcomes",to="backend.dailyhistorysnapshot")),
    ],options={"constraints":[models.UniqueConstraint(fields=("ins_code","version","origin_session","horizon"),name="unique_options_kalman_origin")],
               "indexes":[models.Index(fields=["ins_code","version","-origin_session"],name="options_kalman_origin_idx")]})]
