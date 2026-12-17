from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("campaigns", "0014_multilingual_campaign_delivery")]

    operations = [
        migrations.AddField(
            model_name="campaignschedule",
            name="fallback_to_english",
            field=models.BooleanField(default=False),
        ),
    ]
