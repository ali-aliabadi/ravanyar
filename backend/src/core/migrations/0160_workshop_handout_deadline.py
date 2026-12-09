from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0159_learning_pack_identity_topic")]

    operations = [
        migrations.AddField(
            model_name="workshop",
            name="handout_due_on",
            field=models.DateField(null=True),
        )
    ]
