"""
URL configuration for the campaigns module.

Mounted at `api/v1/campaigns` without a trailing slash (PRD Section 10.1).
"""
from django.urls import path
from .analytics_api import CampaignAnalyticsView

from .distribution_api import DistributionViewSet
from .views import CampaignViewSet

app_name = "campaigns"

campaign_list = CampaignViewSet.as_view({"get": "list", "post": "create"})
campaign_detail = CampaignViewSet.as_view(
    {
        "get": "retrieve",
        "put": "update",
        "patch": "partial_update",
        "delete": "destroy",
    }
)
campaign_submit = CampaignViewSet.as_view({"post": "submit"})
campaign_approve = CampaignViewSet.as_view({"post": "approve"})
campaign_reject = CampaignViewSet.as_view({"post": "reject"})
campaign_revert = CampaignViewSet.as_view({"post": "revert_to_draft"})
campaign_cancel = CampaignViewSet.as_view({"post": "cancel"})
campaign_generate = CampaignViewSet.as_view({"post": "generate"})
campaign_generated_content = CampaignViewSet.as_view({"get": "generated_content"})
campaign_generated_content_detail = CampaignViewSet.as_view(
    {"get": "retrieve_generated_content", "patch": "revise_generated_content"}
)
campaign_regenerate = CampaignViewSet.as_view({"post": "regenerate"})
campaign_personalizations = CampaignViewSet.as_view({
    "get": "list_draft_personalizations", "post": "personalize_generated_content",
})
campaign_sentiment = CampaignViewSet.as_view({"post": "analyze_generated_content"})
campaign_optimizations = CampaignViewSet.as_view({"get": "list_optimizations", "post": "optimize_generated_content"})
campaign_quality_check = CampaignViewSet.as_view({"post": "check_generated_content_quality"})
campaign_content_reviews = CampaignViewSet.as_view({"get": "list_content_reviews"})
campaign_review_submit = CampaignViewSet.as_view({"post": "submit_content_review"})
campaign_review_approve = CampaignViewSet.as_view({"post": "approve_content_review"})
campaign_review_reject = CampaignViewSet.as_view({"post": "reject_content_review"})
campaign_review_template = CampaignViewSet.as_view({
    "get": "list_matching_reviewed_templates", "post": "link_content_review_template",
})
campaign_review_candidates = CampaignViewSet.as_view({"get": "list_review_candidates"})
campaign_review_candidate = CampaignViewSet.as_view({"get": "retrieve_review_candidate"})
campaign_review_audit = CampaignViewSet.as_view({"get": "list_review_audit"})
campaign_translations = CampaignViewSet.as_view({
    "get": "list_draft_translations", "post": "translate_generated_content",
})
campaign_translation = CampaignViewSet.as_view({
    "get": "retrieve_draft_translation", "patch": "review_draft_translation",
})
campaign_translation_revision = CampaignViewSet.as_view({"post": "revise_draft_translation"})
campaign_translation_job = CampaignViewSet.as_view({"get": "draft_translation_job"})
campaign_history = CampaignViewSet.as_view({"get": "history"})
campaign_preview = CampaignViewSet.as_view({"post": "preview"})
campaign_templates = CampaignViewSet.as_view({"get": "templates", "post": "link_template"})
campaign_templates_detail = CampaignViewSet.as_view(
    {
        "patch": "set_default_template",
        "delete": "unlink_template",
    }
)

urlpatterns = [
    path("/<int:pk>/copy", CampaignViewSet.as_view({"patch": "edit_campaign_copy"}), name="campaign-copy"),
    path("/<int:pk>/approved-copy", DistributionViewSet.as_view({"patch": "update_approved_copy"}), name="campaign-approved-copy"),
    path("/<int:pk>/analytics", CampaignAnalyticsView.as_view(), name="campaign-analytics"),
    path("/<int:pk>/runs/<int:run_id>/analytics", CampaignAnalyticsView.as_view(), name="campaign-run-analytics"),
    path("/<int:pk>/generated-content/<int:content_id>/template", campaign_review_template, name="campaign-copy-template"),
    path("/<int:pk>/engagement", DistributionViewSet.as_view({"get": "engagement"}), name="campaign-engagement"),
    path("/<int:pk>/runs/<int:run_id>/engagement", DistributionViewSet.as_view({"get": "engagement"}), name="campaign-run-engagement"),
    path("/<int:pk>/runs/<int:run_id>/deliveries/<int:message_id>/mock-engagement-link", DistributionViewSet.as_view({"get": "mock_engagement_link"}), name="campaign-mock-engagement-link"),
    path("/<int:pk>/runs/<int:run_id>/deliveries/<int:message_id>/revoke-engagement-link", DistributionViewSet.as_view({"post": "revoke_engagement_link"}), name="campaign-revoke-engagement-link"),
    path("/<int:pk>/reach-estimate", DistributionViewSet.as_view({"post": "reach"}), name="campaign-reach-estimate"),
    path("/<int:pk>/schedule", DistributionViewSet.as_view({"post": "create_schedule"}), name="campaign-schedule"),
    path("/<int:pk>/schedules", DistributionViewSet.as_view({"get": "schedules"}), name="campaign-schedules"),
    path("/<int:pk>/schedules/<int:schedule_id>/reschedule", DistributionViewSet.as_view({"post": "reschedule"}), name="campaign-reschedule"),
    path("/<int:pk>/schedules/<int:schedule_id>/cancel", DistributionViewSet.as_view({"post": "cancel_schedule"}), name="campaign-schedule-cancel"),
    path("/<int:pk>/runs", DistributionViewSet.as_view({"get": "runs"}), name="campaign-runs"),
    path("/<int:pk>/runs/<int:run_id>", DistributionViewSet.as_view({"get": "run_detail"}), name="campaign-run"),
    path("/<int:pk>/runs/<int:run_id>/deliveries", DistributionViewSet.as_view({"get": "deliveries"}), name="campaign-deliveries"),
    path("/<int:pk>/runs/<int:run_id>/deliveries/<int:message_id>/retry", DistributionViewSet.as_view({"post": "retry"}), name="campaign-delivery-retry"),
    path("/<int:pk>/runs/<int:run_id>/deliveries/<int:message_id>/content", DistributionViewSet.as_view({"get": "message_content"}), name="campaign-delivery-content"),
    path("/<int:pk>/runs/<int:run_id>/deliveries/<int:message_id>/attempts/<int:attempt_number>/content", DistributionViewSet.as_view({"get": "message_content"}), name="campaign-attempt-content"),
    path("/<int:pk>/provider-readiness", DistributionViewSet.as_view({"get": "readiness"}), name="campaign-provider-readiness"),
    path("/<int:pk>/provider-test-send", DistributionViewSet.as_view({"post": "test_send"}), name="campaign-provider-test-send"),
    path("", campaign_list, name="campaign-list"),
    path("/<int:pk>", campaign_detail, name="campaign-detail"),
    path("/<int:pk>/preview", campaign_preview, name="campaign-preview"),
    path("/<int:pk>/submit", campaign_submit, name="campaign-submit"),
    path("/<int:pk>/approve", campaign_approve, name="campaign-approve"),
    path("/<int:pk>/reject", campaign_reject, name="campaign-reject"),
    path("/<int:pk>/revert-to-draft", campaign_revert, name="campaign-revert"),
    path("/<int:pk>/cancel", campaign_cancel, name="campaign-cancel"),
    path("/<int:pk>/generate", campaign_generate, name="campaign-generate"),
    path("/<int:pk>/generated-content", campaign_generated_content, name="campaign-generated-content"),
    path("/<int:pk>/generated-content/review-candidates", campaign_review_candidates, name="campaign-review-candidates"),
    path("/<int:pk>/generated-content/review-candidates/<int:content_id>",
         campaign_review_candidate, name="campaign-review-candidate"),
    path(
        "/<int:pk>/generated-content/<int:content_id>",
        campaign_generated_content_detail,
        name="campaign-generated-content-detail",
    ),
    path(
        "/<int:pk>/generated-content/<int:content_id>/regenerate",
        campaign_regenerate,
        name="campaign-regenerate",
    ),
    path(
        "/<int:pk>/generated-content/<int:content_id>/personalizations",
        campaign_personalizations,
        name="campaign-personalizations",
    ),
    path("/<int:pk>/generated-content/<int:content_id>/sentiment", campaign_sentiment, name="campaign-sentiment"),
    path("/<int:pk>/generated-content/<int:content_id>/optimizations", campaign_optimizations, name="campaign-optimizations"),
    path("/<int:pk>/generated-content/<int:content_id>/quality-check", campaign_quality_check, name="campaign-quality-check"),
    path("/<int:pk>/generated-content/<int:content_id>/reviews", campaign_content_reviews, name="campaign-content-reviews"),
    path("/<int:pk>/generated-content/<int:content_id>/review-audit", campaign_review_audit, name="campaign-review-audit"),
    path("/<int:pk>/generated-content/<int:content_id>/reviews/<int:review_id>/submit",
         campaign_review_submit, name="campaign-review-submit"),
    path("/<int:pk>/generated-content/<int:content_id>/reviews/<int:review_id>/approve",
         campaign_review_approve, name="campaign-review-approve"),
    path("/<int:pk>/generated-content/<int:content_id>/reviews/<int:review_id>/reject",
         campaign_review_reject, name="campaign-review-reject"),
    path("/<int:pk>/generated-content/<int:content_id>/reviews/<int:review_id>/template",
         campaign_review_template, name="campaign-review-template"),
    path(
        "/<int:pk>/generated-content/<int:content_id>/translations",
        campaign_translations,
        name="campaign-translations",
    ),
    path(
        "/<int:pk>/generated-content/<int:content_id>/translations/<int:translation_id>",
        campaign_translation,
        name="campaign-translation",
    ),
    path(
        "/<int:pk>/generated-content/<int:content_id>/translations/<int:translation_id>/revisions",
        campaign_translation_revision,
        name="campaign-translation-revision",
    ),
    path(
        "/<int:pk>/generated-content/<int:content_id>/translations/jobs",
        campaign_translation_job,
        name="campaign-translation-latest-job",
    ),
    path(
        "/<int:pk>/generated-content/<int:content_id>/translations/jobs/<int:job_id>",
        campaign_translation_job,
        name="campaign-translation-job",
    ),
    path("/<int:pk>/history", campaign_history, name="campaign-history"),
    path("/<int:pk>/templates", campaign_templates, name="campaign-templates"),
    path(
        "/<int:pk>/templates/<int:template_id>",
        campaign_templates_detail,
        name="campaign-template-detail",
    ),
]
