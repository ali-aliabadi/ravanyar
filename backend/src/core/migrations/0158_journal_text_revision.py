from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0157_therapist_exercise_series")]

    operations = [
        migrations.AddField(
            model_name="journalentry",
            name="text_revision",
            field=models.UUIDField(null=True),
        )
    ]
