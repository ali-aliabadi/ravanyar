from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0156_free_pack_anonymous_feedback")]

    operations = [
        migrations.AddField(
            model_name="exercise",
            name="series_index",
            field=models.CharField(max_length=64, blank=True, default=""),
        ),
    ]
