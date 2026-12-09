import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0111_session_note_themes'),
    ]

    operations = [
        migrations.CreateModel(
            name='SessionNoteChange',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('previous_at', models.DateTimeField()),
                ('changed_at', models.DateTimeField()),
                ('note', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='changes', to='core.sessionnote')),
            ],
        ),
    ]
