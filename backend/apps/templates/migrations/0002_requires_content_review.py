from django.db import migrations, models


def tag_reviewed_templates(apps, schema_editor):
    alias = schema_editor.connection.alias
    audit_log = apps.get_model("audit_logs", "AuditLog")
    template = apps.get_model("templates", "MessageTemplate")
    events = audit_log.objects.using(alias).filter(
        action="template.create", entity_type="template", changes__has_key="content_review_id",
    ).values_list("entity_id", flat=True)
    for template_id in events.iterator():
        if template_id.isascii() and template_id.isdigit():
            template.objects.using(alias).filter(pk=int(template_id)).update(requires_content_review=True)


class Migration(migrations.Migration):
    dependencies = [
        ("templates", "0001_initial"),
        ("campaigns", "0009_content_review"),
        ("audit_logs", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="messagetemplate",
            name="requires_content_review",
            field=models.BooleanField(default=False, editable=False),
        ),
        migrations.RunPython(tag_reviewed_templates, migrations.RunPython.noop),
    ]
