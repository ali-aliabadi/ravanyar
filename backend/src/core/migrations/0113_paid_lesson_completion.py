from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0112_session_note_change'),
    ]

    operations = [
        migrations.AddField(
            model_name='learningpackpurchase',
            name='completed_at',
            field=models.DateTimeField(null=True),
        ),
    ]
