from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("transporte", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="student",
            name="is_approved",
            field=models.BooleanField(default=False, verbose_name="aprovado"),
        ),
    ]
