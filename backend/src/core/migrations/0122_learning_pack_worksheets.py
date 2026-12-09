from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0121_marketplace_delivery_dates"),
    ]

    operations = [
        migrations.AddField(
            model_name="learningpack",
            name="worksheet_text",
            field=models.TextField(blank=True, default="", max_length=6000),
        ),
        migrations.AddField(
            model_name="learningpackedition",
            name="worksheet_snapshot",
            field=models.TextField(blank=True, default="", max_length=6000),
        ),
    ]
