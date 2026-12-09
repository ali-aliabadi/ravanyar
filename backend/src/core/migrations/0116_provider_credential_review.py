import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0115_learning_payment_reconciliation"),
    ]

    operations = [
        migrations.AddField(
            model_name="catalogproduct",
            name="provider_credential_checked_at",
            field=models.DateTimeField(null=True),
        ),
        migrations.AddField(
            model_name="catalogproduct",
            name="provider_credential_checked_by",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
