from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0160_workshop_handout_deadline")]

    operations = [
        migrations.AddField(
            model_name="account",
            name="academic_study_ct",
            field=models.BinaryField(null=True),
        )
    ]
