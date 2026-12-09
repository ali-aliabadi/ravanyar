from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0118_workshop_payment_reconciliation"),
    ]

    operations = [
        migrations.AddField(
            model_name="workshopcheckout",
            name="seat_cancelled_at",
            field=models.DateTimeField(null=True),
        ),
    ]
