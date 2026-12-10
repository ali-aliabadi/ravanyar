import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0166_planner_reminder_preference")]

    operations = [
        migrations.CreateModel(
            name="RecordProfileChange",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("changed_at", models.DateTimeField(auto_now_add=True)),
                ("fields_ct", models.BinaryField()),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, to="core.account"
                    ),
                ),
            ],
            options={
                "indexes": [
                    models.Index(fields=["owner", "-changed_at"], name="profile_change_history_idx")
                ],
            },
        ),
    ]
