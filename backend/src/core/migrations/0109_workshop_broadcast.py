from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0108_video_room_closure'),
    ]

    operations = [
        migrations.AddField(
            model_name='workshop',
            name='broadcast_finished_at',
            field=models.DateTimeField(null=True),
        ),
        migrations.AddField(
            model_name='workshop',
            name='broadcast_id',
            field=models.UUIDField(null=True),
        ),
        migrations.AddField(
            model_name='workshop',
            name='broadcast_started_at',
            field=models.DateTimeField(null=True),
        ),
        migrations.AddField(
            model_name='workshop',
            name='broadcast_version',
            field=models.CharField(blank=True, default='', max_length=32),
        ),
    ]
