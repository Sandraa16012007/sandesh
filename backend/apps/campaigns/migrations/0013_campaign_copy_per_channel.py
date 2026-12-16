from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("campaigns", "0012_engagement_events")]

    operations = [
        migrations.RemoveConstraint(model_name="campaigntemplate", name="uniq_campaign_template_language"),
        migrations.AddConstraint(
            model_name="campaigntemplate",
            constraint=models.UniqueConstraint(
                fields=("campaign", "language", "channel_hint_snapshot"), name="uniq_campaign_template_lang_channel",
            ),
        ),
    ]
