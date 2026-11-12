import django.core.validators
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("masters", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="MessageTemplate",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=200, verbose_name="name")),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("PUBLIC_AWARENESS", "Public Awareness"),
                            ("HEALTH_AWARENESS", "Health Awareness"),
                            ("EMERGENCY_ALERT", "Emergency Alert"),
                            ("EDUCATIONAL_NOTIFICATION", "Educational Notification"),
                            ("ORGANIZATIONAL_ANNOUNCEMENT", "Organizational Announcement"),
                        ],
                        max_length=40,
                        verbose_name="category",
                    ),
                ),
                (
                    "channel_hint",
                    models.CharField(
                        choices=[
                            ("ANY", "Any"),
                            ("EMAIL", "Email"),
                            ("SMS", "SMS"),
                            ("WHATSAPP", "WhatsApp"),
                        ],
                        default="ANY",
                        max_length=20,
                        verbose_name="channel hint",
                    ),
                ),
                (
                    "subject",
                    models.CharField(
                        blank=True,
                        default="",
                        help_text="Required for EMAIL channel_hint.",
                        max_length=200,
                        verbose_name="subject",
                    ),
                ),
                (
                    "content",
                    models.TextField(
                        help_text="Template body. Use {{placeholder}} syntax. Max 5000 chars.",
                        validators=[django.core.validators.MaxLengthValidator(5000)],
                        verbose_name="content",
                    ),
                ),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="is active")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="created at")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="updated at")),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="created_templates",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="created by",
                    ),
                ),
                (
                    "language",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="message_templates",
                        to="masters.language",
                        verbose_name="language",
                    ),
                ),
                (
                    "updated_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="updated_templates",
                        to=settings.AUTH_USER_MODEL,
                        verbose_name="updated by",
                    ),
                ),
            ],
            options={
                "verbose_name": "message template",
                "verbose_name_plural": "message templates",
                "db_table": "message_templates",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="messagetemplate",
            index=models.Index(fields=["is_active"], name="template_is_active_idx"),
        ),
        migrations.AddIndex(
            model_name="messagetemplate",
            index=models.Index(fields=["category"], name="template_category_idx"),
        ),
        migrations.AddIndex(
            model_name="messagetemplate",
            index=models.Index(fields=["language"], name="template_language_idx"),
        ),
        migrations.AddConstraint(
            model_name="messagetemplate",
            constraint=models.UniqueConstraint(fields=("name", "language"), name="uniq_template_name_language"),
        ),
    ]

