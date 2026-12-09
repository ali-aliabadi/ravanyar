from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0119_workshop_paid_seat_cancellation"),
    ]

    operations = [
        migrations.AddField(
            model_name="workshopcheckout",
            name="refund_requested_at",
            field=models.DateTimeField(null=True),
        ),
        migrations.AddField(
            model_name="workshopcheckout",
            name="refund_review_version",
            field=models.CharField(blank=True, default="", max_length=32),
        ),
    ]
