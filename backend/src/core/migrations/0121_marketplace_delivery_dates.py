from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0120_workshop_refund_review"),
    ]

    operations = [
        migrations.AddField(
            model_name="catalogordersandboxpayment",
            name="delivered_at",
            field=models.DateTimeField(null=True),
        ),
        migrations.AddField(
            model_name="catalogordersandboxpayment",
            name="dispatched_at",
            field=models.DateTimeField(null=True),
        ),
        migrations.AddConstraint(
            model_name="catalogordersandboxpayment",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("delivered_at__isnull", True),
                    models.Q(
                        ("delivered_at__gte", models.F("dispatched_at")),
                        ("dispatched_at__isnull", False),
                    ),
                    _connector="OR",
                ),
                name="marketplace_delivery_follows_dispatch",
            ),
        ),
    ]
