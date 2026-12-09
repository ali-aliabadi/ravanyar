import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0161_academic_study_progress")]

    operations = [
        migrations.AddField(
            model_name="workshop",
            name="usefulness_tally_ct",
            field=models.BinaryField(null=True),
        ),
        migrations.CreateModel(
            name="WorkshopUsefulnessReceipt",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("receipt_index", models.CharField(max_length=64, unique=True)),
                ("version", models.CharField(max_length=32)),
                (
                    "workshop",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to="core.workshop"
                    ),
                ),
            ],
        ),
    ]
