from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("panel_admin", "0006_banner_created_by"),
    ]

    operations = [
        migrations.AlterField(
            model_name="banner",
            name="link",
            field=models.CharField(blank=True, max_length=500, null=True),
        ),
    ]
