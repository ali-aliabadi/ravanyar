from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0163_therapist_experience_years")]

    operations = [
        migrations.AddField(
            model_name="sessionnote",
            name="draft_follow_up_ct",
            field=models.BinaryField(null=True),
        )
    ]
