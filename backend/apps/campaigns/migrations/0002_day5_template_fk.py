import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("campaigns", "0001_initial"),
        ("templates", "0001_initial"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="campaigntemplate",
            name="uniq_campaign_template",
        ),
        migrations.RemoveField(
            model_name="campaigntemplate",
            name="template_id",
        ),
        migrations.AddField(
            model_name="campaigntemplate",
            name="template",
            field=models.ForeignKey(
                default=1,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="campaign_links",
                to="templates.messagetemplate",
                verbose_name="template",
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="campaigntemplate",
            name="template_name",
            field=models.CharField(blank=True, default="", max_length=200, verbose_name="template name"),
        ),
        migrations.AddField(
            model_name="campaigntemplate",
            name="channel_hint_snapshot",
            field=models.CharField(blank=True, default="", max_length=20, verbose_name="channel hint snapshot"),
        ),
        migrations.AddConstraint(
            model_name="campaigntemplate",
            constraint=models.UniqueConstraint(fields=("campaign", "template"), name="uniq_campaign_template"),
        ),
    ]

