from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0162_workshop_usefulness")]

    operations = [
        migrations.AddField(
            model_name="therapistprofile",
            name="experience_years",
            field=models.PositiveSmallIntegerField(null=True),
        )
    ]
