"""
Audit action constants for SANDESH platform.
Adheres to PRD Section 8.2 D2-15 and 9.11.
"""


class AuditAction:
    # Authentication events
    AUTH_LOGIN = "auth.login"
    AUTH_LOGIN_FAILED = "auth.login_failed"
    AUTH_LOGOUT = "auth.logout"
    AUTH_PASSWORD_CHANGE = "auth.password_change"
    AUTH_PASSWORD_RESET = "auth.password_reset"
    AUTH_SET_PASSWORD = "auth.set_password"

    # User lifecycle events
    USER_INVITE = "user.invite"
    USER_APPROVE = "user.approve"
    USER_REJECT = "user.reject"
    USER_ROLE_CHANGE = "user.role_change"
    USER_UPDATE = "user.update"
    USER_DEACTIVATE = "user.deactivate"
    USER_ACTIVATE = "user.activate"
    USER_RESEND_INVITE = "user.resend_invite"

    # Audience lifecycle events
    AUDIENCE_CREATE = "audience.create"
    AUDIENCE_UPDATE = "audience.update"
    AUDIENCE_ACTIVATE = "audience.activate"
    AUDIENCE_DEACTIVATE = "audience.deactivate"
    AUDIENCE_OPT_OUT = "audience.opt_out"
    AUDIENCE_OPT_IN = "audience.opt_in"
    AUDIENCE_BULK_STATUS = "audience.bulk_status"
    AUDIENCE_DELETE = "audience.delete"

    # Segment lifecycle events
    SEGMENT_CREATE = "segment.create"
    SEGMENT_UPDATE = "segment.update"
    SEGMENT_ARCHIVE = "segment.archive"
    SEGMENT_DELETE = "segment.delete"
    SEGMENT_DUPLICATE = "segment.duplicate"
    SEGMENT_RECOUNT = "segment.recount"

    # Campaign lifecycle events
    CAMPAIGN_CREATE = "campaign.create"
    CAMPAIGN_UPDATE = "campaign.update"
    CAMPAIGN_DELETE = "campaign.delete"
    CAMPAIGN_SUBMIT = "campaign.submit"
    CAMPAIGN_APPROVE = "campaign.approve"
    CAMPAIGN_REJECT = "campaign.reject"
    CAMPAIGN_REVERT = "campaign.revert"
    CAMPAIGN_CANCEL = "campaign.cancel"
    CAMPAIGN_STATUS_CHANGE = "campaign.status_change"
    CAMPAIGN_TEMPLATE_LINK = "campaign.template_link"
    CAMPAIGN_TEMPLATE_UNLINK = "campaign.template_unlink"
    CAMPAIGN_AI_GENERATE = "campaign.ai_generate"
    CAMPAIGN_DISTRIBUTION_CREATE = "campaign.distribution.create"
    CAMPAIGN_DISTRIBUTION_RESCHEDULE = "campaign.distribution.reschedule"
    CAMPAIGN_DISTRIBUTION_CANCEL = "campaign.distribution.cancel"
    CAMPAIGN_DISTRIBUTION_RETRY = "campaign.distribution.retry"
    CAMPAIGN_DISTRIBUTION_TEST_SEND = "campaign.distribution.test_send"
    CAMPAIGN_ENGAGEMENT_REVOKE = "campaign.engagement.revoke"
    CAMPAIGN_RUN_START = "campaign.run.start"
    CAMPAIGN_RUN_FINISH = "campaign.run.finish"
    CAMPAIGN_TRANSLATION_REVIEW = "campaign.translation_review"
    CONTENT_QUALITY_CHECK = "content.quality_check"
    CONTENT_REVIEW_SUBMIT = "content.review_submit"
    CONTENT_REVIEW_APPROVE = "content.review_approve"
    CONTENT_REVIEW_REJECT = "content.review_reject"
    CONTENT_REVIEW_TEMPLATE_LINK = "content.review_template_link"

    # Template lifecycle events
    TEMPLATE_CREATE = "template.create"
    TEMPLATE_UPDATE = "template.update"
    TEMPLATE_DELETE = "template.delete"
    TEMPLATE_ACTIVATE = "template.activate"
    TEMPLATE_DEACTIVATE = "template.deactivate"
    TEMPLATE_DUPLICATE = "template.duplicate"

