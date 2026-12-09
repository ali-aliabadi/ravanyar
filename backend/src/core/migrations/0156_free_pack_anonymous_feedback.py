import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0155_workplace_invite_expiry")]

    operations = [
        migrations.AddField(
            model_name="learningpackedition",
            name="feedback_tally_ct",
            field=models.BinaryField(null=True),
        ),
        migrations.CreateModel(
            name="LearningPackFeedbackReceipt",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("receipt_index", models.CharField(max_length=64, unique=True)),
                ("version", models.CharField(max_length=32)),
                ("submitted_at", models.DateTimeField(auto_now_add=True)),
                (
                    "edition",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to="core.learningpackedition"
                    ),
                ),
            ],
        ),
    ]
