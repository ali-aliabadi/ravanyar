from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0165_planner_subscription")]

    operations = [
        migrations.AddField(
            model_name="account",
            name="planner_reminder_ct",
            field=models.BinaryField(null=True),
        ),
    ]
