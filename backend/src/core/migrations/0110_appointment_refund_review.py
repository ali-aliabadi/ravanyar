from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0109_workshop_broadcast'),
    ]

    operations = [
        migrations.AddField(
            model_name='checkout',
            name='refund_requested_at',
            field=models.DateTimeField(null=True),
        ),
        migrations.AddField(
            model_name='checkout',
            name='refund_review_version',
            field=models.CharField(blank=True, default='', max_length=32),
        ),
    ]
