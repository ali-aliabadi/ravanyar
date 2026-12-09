from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0110_appointment_refund_review'),
    ]

    operations = [
        migrations.AddField(
            model_name='sessionnote',
            name='themes_ct',
            field=models.BinaryField(null=True),
        ),
    ]
