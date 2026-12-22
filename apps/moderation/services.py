from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.common.models import PublicationStatusChoices
from apps.community.models import PostModerationStatusChoices
from apps.moderation.models import (
    ModerationAction,
    ModerationActionTypeChoices,
    UserBlock,
    UserMute,
)
from apps.plans.models import PlanStatusChoices
from apps.reports.models import ContentReport, ReportStatusChoices
from apps.social.models import ConnectionRequest, ConnectionStatusChoices, UserFollow


@transaction.atomic
def block_user(blocker, target_user, reason: str = ""):
    if blocker.id == target_user.id:
        raise ValidationError({"user": "You cannot block yourself."})

    block_obj, created = UserBlock.objects.get_or_create(
        blocker=blocker,
        blocked=target_user,
        defaults={"reason": reason},
    )

    # Remove asymmetric follows and active/pending connections between the users
    UserFollow.objects.filter(
        Q(follower=blocker, following=target_user) | Q(follower=target_user, following=blocker)
    ).delete()
    ConnectionRequest.objects.filter(
        Q(sender=blocker, receiver=target_user) | Q(sender=target_user, receiver=blocker),
        status__in=[ConnectionStatusChoices.PENDING, ConnectionStatusChoices.ACCEPTED],
    ).update(status=ConnectionStatusChoices.CANCELLED, responded_at=timezone.now())

    return block_obj, created


def unblock_user(blocker, target_user) -> bool:
    deleted, _ = UserBlock.objects.filter(blocker=blocker, blocked=target_user).delete()
    return deleted > 0


def mute_user(muter, target_user):
    if muter.id == target_user.id:
        raise ValidationError({"user": "You cannot mute yourself."})
    return UserMute.objects.get_or_create(muter=muter, muted=target_user)


def unmute_user(muter, target_user) -> bool:
    deleted, _ = UserMute.objects.filter(muter=muter, muted=target_user).delete()
    return deleted > 0


@transaction.atomic
def execute_moderation_on_report(
    moderator,
    report: ContentReport,
    action_type: str,
    reason: str = "",
    resolution_note: str = "",
) -> ModerationAction:
    if action_type not in ModerationActionTypeChoices.values:
        raise ValidationError({"action_type": "Invalid moderation action."})

    action_kwargs = {
        "moderator": moderator,
        "report": report,
        "action_type": action_type,
        "reason": reason,
    }

    if action_type == ModerationActionTypeChoices.REMOVE_POST and report.reported_post:
        report.reported_post.moderation_status = PostModerationStatusChoices.REMOVED
        report.reported_post.save(update_fields=["moderation_status", "updated_at"])
        action_kwargs["target_post"] = report.reported_post
    elif action_type == ModerationActionTypeChoices.REJECT_POST and report.reported_post:
        report.reported_post.moderation_status = PostModerationStatusChoices.REJECTED
        report.reported_post.save(update_fields=["moderation_status", "updated_at"])
        action_kwargs["target_post"] = report.reported_post
    elif action_type == ModerationActionTypeChoices.SUSPEND_USER and report.reported_user:
        report.reported_user.suspend(reason=reason)
        action_kwargs["target_user"] = report.reported_user
    elif action_type == ModerationActionTypeChoices.UNPUBLISH_BUSINESS and report.reported_business:
        report.reported_business.publication_status = PublicationStatusChoices.REJECTED
        report.reported_business.save(update_fields=["publication_status", "updated_at"])
        action_kwargs["target_business"] = report.reported_business
    elif action_type == ModerationActionTypeChoices.UNPUBLISH_CREATOR and report.reported_creator:
        report.reported_creator.publication_status = PublicationStatusChoices.REJECTED
        report.reported_creator.save(update_fields=["publication_status", "updated_at"])
        action_kwargs["target_creator"] = report.reported_creator
    elif action_type == ModerationActionTypeChoices.CANCEL_EVENT and report.reported_event:
        report.reported_event.publication_status = PublicationStatusChoices.REJECTED
        report.reported_event.save(update_fields=["publication_status", "updated_at"])
        action_kwargs["target_event"] = report.reported_event
    elif action_type == ModerationActionTypeChoices.CANCEL_PLAN and report.reported_plan:
        report.reported_plan.status = PlanStatusChoices.CANCELLED
        report.reported_plan.save(update_fields=["status", "updated_at"])
        action_kwargs["target_plan"] = report.reported_plan

    action = ModerationAction.objects.create(**action_kwargs)

    report.status = (
        ReportStatusChoices.DISMISSED
        if action_type == ModerationActionTypeChoices.DISMISS_REPORT
        else ReportStatusChoices.ACTION_TAKEN
    )
    report.reviewed_by = moderator
    report.reviewed_at = timezone.now()
    report.resolution_note = resolution_note or reason
    report.save(update_fields=["status", "reviewed_by", "reviewed_at", "resolution_note", "updated_at"])
    return action
