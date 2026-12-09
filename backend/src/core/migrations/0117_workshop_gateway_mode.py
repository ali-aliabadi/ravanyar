import core.zarinpal
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0116_provider_credential_review"),
    ]

    operations = [
        migrations.AddField(
            model_name="workshopcheckout",
            name="gateway_account_index",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="workshopcheckout",
            name="gateway_mode",
            field=models.CharField(
                choices=[("sandbox", "Sandbox"), ("live", "Live")],
                default=core.zarinpal.Mode["SANDBOX"],
                max_length=8,
            ),
        ),
        migrations.AddConstraint(
            model_name="workshopcheckout",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(
                        ("gateway_account_index", ""),
                        ("gateway_mode", core.zarinpal.Mode["SANDBOX"]),
                    ),
                    models.Q(
                        ("gateway_mode", core.zarinpal.Mode["LIVE"]),
                        models.Q(("gateway_account_index", ""), _negated=True),
                    ),
                    _connector="OR",
                ),
                name="workshop_environment_requires_gateway_account",
            ),
        ),
    ]
