from django.db import models


class EngagementEvent(models.Model):
    key = models.CharField(max_length=64, unique=True)
    source = models.CharField(max_length=12)
    kind = models.CharField(max_length=24)
    occurred_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    attempt = models.ForeignKey("campaigns.CampaignDeliveryAttempt", null=True, on_delete=models.CASCADE)
    provider_message_id = models.CharField(max_length=255, blank=True)
    reference = models.UUIDField(null=True)
    channel = models.CharField(max_length=8, blank=True)
    language = models.CharField(max_length=8, blank=True)
    next_match_at = models.DateTimeField(null=True, db_index=True)


class EngagementLink(models.Model):
    attempt = models.OneToOneField("campaigns.CampaignDeliveryAttempt", on_delete=models.CASCADE)
    digest = models.CharField(max_length=64, unique=True)
    action = models.CharField(max_length=24, default="campaign_engagement")
    destination = models.URLField(blank=True, max_length=500)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True)


class EngagementFeedback(models.Model):
    event = models.OneToOneField(EngagementEvent, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField()
    comment = models.TextField(blank=True)
    sentiment_status = models.CharField(max_length=12, default="pending", db_index=True)
    sentiment_label = models.CharField(max_length=12, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5),
                                              name="engagement_feedback_rating_range")]
