from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("backend","0005_options_snapshot")]
    operations = [migrations.AddField(model_name="optionssnapshot",name="underlying_observations",field=models.JSONField(default=dict))]
