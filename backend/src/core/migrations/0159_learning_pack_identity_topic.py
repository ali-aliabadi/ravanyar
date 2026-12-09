from django.db import migrations, models

CHOICES = [
    ("", "None"),
    ("relationships", "Relationships"),
    ("grief", "Grief"),
    ("emotion", "Emotion"),
    ("setbacks", "Setbacks"),
    ("identity", "Identity"),
]


class Migration(migrations.Migration):
    dependencies = [("core", "0158_journal_text_revision")]

    operations = [
        migrations.AlterField(
            model_name="learningpack",
            name="arts_topic",
            field=models.CharField(blank=True, choices=CHOICES, default="", max_length=16),
        ),
        migrations.AlterField(
            model_name="learningpackedition",
            name="arts_topic",
            field=models.CharField(blank=True, choices=CHOICES, default="", max_length=16),
        ),
    ]
