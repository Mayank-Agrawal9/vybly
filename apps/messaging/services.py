import secrets

from django.apps import apps
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.messaging.models import (
    Conversation,
    ConversationMute,
    ConversationParticipant,
    ConversationTypeChoices,
    Message,
    MessageAttachment,
    MessageDeletion,
    MessageReaction,
    MessageReadStatus,
    MessageTypeChoices,
    ParticipantRoleChoices,
    PinnedMessage,
    StarredMessage,
)
from apps.profiles.models import MessagePrivacyChoices
from apps.profiles.services import are_users_blocked, are_users_connected


def ensure_participant(user, conversation: Conversation) -> ConversationParticipant:
    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=user,
        is_active=True,
    ).first()
    if not participant:
        raise PermissionDenied("You are not a participant in this conversation.")
    return participant


def ensure_group_admin(user, conversation: Conversation) -> ConversationParticipant:
    if not conversation.is_group:
        raise ValidationError({"conversation": "This action is only supported for group conversations."})
    participant = ensure_participant(user, conversation)
    if participant.role != ParticipantRoleChoices.ADMIN:
        raise PermissionDenied("Only group admins can perform this action.")
    return participant


def _validate_messaging_allowed(sender, recipients: list, conversation_type: str):
    for recipient in recipients:
        if recipient.id == sender.id:
            continue
        if not recipient.is_active or recipient.is_suspended:
            raise ValidationError({"participants": "Cannot message an inactive or suspended user."})
        if are_users_blocked(sender, recipient):
            raise PermissionDenied("Messaging is restricted due to a block between users.")

        if conversation_type in (ConversationTypeChoices.PERSONAL, ConversationTypeChoices.GROUP):
            profile = getattr(recipient, "personal_profile", None)
            if profile:
                if profile.allow_messages_from == MessagePrivacyChoices.NONE:
                    raise PermissionDenied("This user is not accepting messages.")
                if (
                    conversation_type == ConversationTypeChoices.PERSONAL
                    and profile.allow_messages_from == MessagePrivacyChoices.CONNECTIONS
                    and not are_users_connected(sender, recipient)
                ):
                    raise PermissionDenied("This user accepts messages from connections only.")


def _broadcast(fn_name: str, *args, **kwargs):
    from apps.messaging import consumers

    fn = getattr(consumers, fn_name)
    if transaction.get_connection().in_atomic_block:
        transaction.on_commit(lambda: fn(*args, **kwargs))
    else:
        fn(*args, **kwargs)


def on_message_created(message: Message):
    """
    Broadcast newly persisted messages to connected WebSocket room and inbox listeners
    after the database transaction commits.
    """
    _broadcast("broadcast_message_created", message)


def _display_name(user) -> str:
    p = getattr(user, "personal_profile", None)
    if p and (p.full_name or p.username):
        return p.full_name or p.username
    return user.mobile_number or user.email or str(user.id)


def _create_system_message(conversation: Conversation, actor, body: str) -> Message:
    msg = Message.objects.create(
        conversation=conversation,
        sender=actor,
        message_type=MessageTypeChoices.SYSTEM,
        body=body,
    )
    conversation.last_message_at = msg.created_at
    conversation.save(update_fields=["last_message_at", "updated_at"])
    on_message_created(msg)
    return msg


@transaction.atomic
def get_or_create_context_conversation(
    initiator,
    participants: list,
    conversation_type: str = ConversationTypeChoices.PERSONAL,
    title: str = "",
    business=None,
    opportunity=None,
    event=None,
    plan=None,
) -> Conversation:
    if conversation_type == ConversationTypeChoices.GROUP:
        return create_group_conversation(
            creator=initiator,
            title=title or "New Group",
            participants=participants,
        )

    unique_users = {u.id: u for u in [initiator, *participants]}
    other_users = [u for uid, u in unique_users.items() if uid != initiator.id]
    if not other_users:
        raise ValidationError({"participant_ids": "At least one other participant is required."})

    _validate_messaging_allowed(initiator, other_users, conversation_type)

    if len(unique_users) == 2:
        other = other_users[0]
        existing_qs = Conversation.objects.filter(
            conversation_type=conversation_type,
            is_group=False,
            business=business,
            opportunity=opportunity,
            event=event,
            plan=plan,
            participants__user=initiator,
            participants__is_active=True,
        ).filter(
            participants__user=other,
            participants__is_active=True,
        )
        for conv in existing_qs:
            if conv.participants.filter(is_active=True).count() == 2:
                return conv

    conv = Conversation.objects.create(
        conversation_type=conversation_type,
        is_group=False,
        title=title,
        created_by=initiator,
        business=business,
        opportunity=opportunity,
        event=event,
        plan=plan,
    )
    ConversationParticipant.objects.bulk_create(
        [
            ConversationParticipant(
                conversation=conv,
                user=u,
                role=ParticipantRoleChoices.MEMBER,
                is_active=True,
            )
            for u in unique_users.values()
        ]
    )
    return conv


@transaction.atomic
def create_group_conversation(
    creator,
    title: str,
    participants: list,
    description: str = "",
    avatar=None,
    only_admins_can_send: bool = False,
    only_admins_can_edit_info: bool = True,
) -> Conversation:
    if not title or not title.strip():
        raise ValidationError({"title": "Group title is required."})

    unique_others = {u.id: u for u in participants if u.id != creator.id}
    other_users = list(unique_others.values())
    if not other_users:
        raise ValidationError({"participant_ids": "Select at least one member to create a group."})

    _validate_messaging_allowed(creator, other_users, ConversationTypeChoices.GROUP)

    conv = Conversation.objects.create(
        conversation_type=ConversationTypeChoices.GROUP,
        is_group=True,
        title=title.strip(),
        description=description.strip(),
        avatar=avatar,
        only_admins_can_send=only_admins_can_send,
        only_admins_can_edit_info=only_admins_can_edit_info,
        created_by=creator,
    )

    rows = [
        ConversationParticipant(
            conversation=conv,
            user=creator,
            role=ParticipantRoleChoices.ADMIN,
            is_active=True,
        )
    ] + [
        ConversationParticipant(
            conversation=conv,
            user=u,
            role=ParticipantRoleChoices.MEMBER,
            is_active=True,
        )
        for u in other_users
    ]
    ConversationParticipant.objects.bulk_create(rows)

    _create_system_message(conv, creator, f"{_display_name(creator)} created group '{conv.title}'.")
    return conv


@transaction.atomic
def update_group_conversation(user, conversation: Conversation, validated_data: dict) -> Conversation:
    if not conversation.is_group:
        raise ValidationError({"conversation": "Only group conversations can be updated."})

    participant = ensure_participant(user, conversation)
    admin_only_fields = {"only_admins_can_send", "only_admins_can_edit_info"}
    if any(k in validated_data for k in admin_only_fields) or conversation.only_admins_can_edit_info:
        if participant.role != ParticipantRoleChoices.ADMIN:
            raise PermissionDenied("Only group admins can update group settings or info.")

    old_title = conversation.title
    for field, value in validated_data.items():
        setattr(conversation, field, value)
    conversation.save()

    if "title" in validated_data and validated_data["title"] != old_title:
        _create_system_message(
            conversation, user, f"{_display_name(user)} changed the group name to '{conversation.title}'."
        )

    _broadcast("broadcast_group_updated", conversation)
    return conversation


@transaction.atomic
def add_group_members(admin_user, conversation: Conversation, users: list) -> list:
    ensure_group_admin(admin_user, conversation)
    _validate_messaging_allowed(admin_user, users, ConversationTypeChoices.GROUP)

    added_names = []
    added_participants = []
    for target in users:
        participant, created = ConversationParticipant.objects.get_or_create(
            conversation=conversation,
            user=target,
            defaults={
                "role": ParticipantRoleChoices.MEMBER,
                "is_active": True,
            },
        )
        if not created and not participant.is_active:
            participant.is_active = True
            participant.left_at = None
            participant.role = ParticipantRoleChoices.MEMBER
            participant.save(update_fields=["is_active", "left_at", "role", "updated_at"])
            created = True

        if created:
            added_names.append(_display_name(target))
        added_participants.append(participant)

    if added_names:
        _create_system_message(
            conversation,
            admin_user,
            f"{_display_name(admin_user)} added {', '.join(added_names)}.",
        )
        _broadcast("broadcast_group_updated", conversation)

    return added_participants


@transaction.atomic
def remove_group_member(admin_user, conversation: Conversation, target_user) -> None:
    ensure_group_admin(admin_user, conversation)
    if target_user.id == admin_user.id:
        raise ValidationError({"user": "Use the leave endpoint to leave the group yourself."})

    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=target_user,
        is_active=True,
    ).first()
    if not participant:
        raise ValidationError({"user": "User is not an active member of this group."})

    participant.is_active = False
    participant.left_at = timezone.now()
    participant.save(update_fields=["is_active", "left_at", "updated_at"])

    _create_system_message(
        conversation,
        admin_user,
        f"{_display_name(admin_user)} removed {_display_name(target_user)}.",
    )
    _broadcast("broadcast_group_updated", conversation)


@transaction.atomic
def set_group_member_role(admin_user, conversation: Conversation, target_user, role: str) -> ConversationParticipant:
    ensure_group_admin(admin_user, conversation)
    if role not in ParticipantRoleChoices.values:
        raise ValidationError({"role": "Invalid role."})

    participant = ConversationParticipant.objects.filter(
        conversation=conversation,
        user=target_user,
        is_active=True,
    ).first()
    if not participant:
        raise ValidationError({"user": "User is not an active member of this group."})

    if participant.role == ParticipantRoleChoices.ADMIN and role != ParticipantRoleChoices.ADMIN:
        other_admins = ConversationParticipant.objects.filter(
            conversation=conversation,
            role=ParticipantRoleChoices.ADMIN,
            is_active=True,
        ).exclude(user=target_user).exists()
        if not other_admins:
            raise ValidationError({"role": "Cannot demote the only remaining group admin."})

    participant.role = role
    participant.save(update_fields=["role", "updated_at"])
    _broadcast("broadcast_group_updated", conversation)
    return participant


@transaction.atomic
def leave_group_conversation(user, conversation: Conversation) -> None:
    if not conversation.is_group:
        raise ValidationError({"conversation": "You can only leave group conversations."})
    participant = ensure_participant(user, conversation)

    was_admin = participant.role == ParticipantRoleChoices.ADMIN
    participant.is_active = False
    participant.left_at = timezone.now()
    participant.save(update_fields=["is_active", "left_at", "updated_at"])

    if was_admin:
        has_other_admin = ConversationParticipant.objects.filter(
            conversation=conversation,
            role=ParticipantRoleChoices.ADMIN,
            is_active=True,
        ).exists()
        if not has_other_admin:
            next_member = (
                ConversationParticipant.objects.filter(conversation=conversation, is_active=True)
                .order_by("created_at")
                .first()
            )
            if next_member:
                next_member.role = ParticipantRoleChoices.ADMIN
                next_member.save(update_fields=["role", "updated_at"])

    _create_system_message(conversation, user, f"{_display_name(user)} left the group.")
    _broadcast("broadcast_group_updated", conversation)


@transaction.atomic
def generate_group_invite_link(admin_user, conversation: Conversation) -> str:
    ensure_group_admin(admin_user, conversation)
    conversation.invite_link_token = secrets.token_urlsafe(24)
    conversation.save(update_fields=["invite_link_token", "updated_at"])
    return conversation.invite_link_token


@transaction.atomic
def revoke_group_invite_link(admin_user, conversation: Conversation) -> None:
    ensure_group_admin(admin_user, conversation)
    conversation.invite_link_token = None
    conversation.save(update_fields=["invite_link_token", "updated_at"])


@transaction.atomic
def join_group_by_invite_token(user, token: str) -> Conversation:
    conversation = Conversation.objects.filter(
        is_group=True, invite_link_token=token
    ).first()
    if not conversation:
        raise ValidationError({"token": "Invalid or revoked group invite link."})

    if conversation.created_by and are_users_blocked(user, conversation.created_by):
        raise PermissionDenied("You cannot join this group.")

    participant, created = ConversationParticipant.objects.get_or_create(
        conversation=conversation,
        user=user,
        defaults={"role": ParticipantRoleChoices.MEMBER, "is_active": True},
    )
    if not created and not participant.is_active:
        participant.is_active = True
        participant.left_at = None
        participant.role = ParticipantRoleChoices.MEMBER
        participant.save(update_fields=["is_active", "left_at", "role", "updated_at"])
        created = True

    if created:
        _create_system_message(conversation, user, f"{_display_name(user)} joined via invite link.")
        _broadcast("broadcast_group_updated", conversation)
    return conversation


def _infer_message_type(requested_type: str, attachments: list) -> str:
    if requested_type and requested_type != MessageTypeChoices.TEXT:
        return requested_type
    if not attachments:
        return MessageTypeChoices.TEXT
    name = (getattr(attachments[0], "name", "") or "").lower()
    if name.endswith((".jpg", ".jpeg", ".png", ".webp")):
        return MessageTypeChoices.IMAGE
    return MessageTypeChoices.FILE


@transaction.atomic
def send_message(
    sender,
    conversation: Conversation,
    body: str = "",
    attachments: list = None,
    reply_to: Message = None,
    message_type: str = MessageTypeChoices.TEXT,
    forwarded_from: Message = None,
    is_forwarded: bool = False,
) -> Message:
    participant = ensure_participant(sender, conversation)
    if conversation.is_group and conversation.only_admins_can_send:
        if participant.role != ParticipantRoleChoices.ADMIN:
            raise PermissionDenied("Only group admins can send messages in this group.")

    if message_type == MessageTypeChoices.SYSTEM:
        raise ValidationError({"message_type": "Cannot manually send system messages."})

    if not (body and body.strip()) and not attachments and not forwarded_from:
        raise ValidationError({"body": "Message body or attachment is required."})

    if reply_to and reply_to.conversation_id != conversation.id:
        raise ValidationError({"reply_to": "Replied message does not belong to this conversation."})

    other_participants = [
        p.user
        for p in conversation.participants.select_related("user__personal_profile").filter(is_active=True)
        if p.user_id != sender.id
    ]
    if not conversation.is_group:
        for other in other_participants:
            if are_users_blocked(sender, other):
                raise PermissionDenied("Cannot send messages in a conversation with a blocked user.")

    resolved_type = _infer_message_type(message_type, attachments or [])
    msg = Message.objects.create(
        conversation=conversation,
        sender=sender,
        message_type=resolved_type,
        body=(body or "").strip(),
        reply_to=reply_to,
        forwarded_from=forwarded_from,
        is_forwarded=is_forwarded,
    )

    if attachments:
        MessageAttachment.objects.bulk_create(
            [
                MessageAttachment(
                    message=msg,
                    file=f,
                    file_name=getattr(f, "name", "")[:255],
                    file_size=getattr(f, "size", 0),
                )
                for f in attachments
            ]
        )

    MessageReadStatus.objects.get_or_create(message=msg, user=sender)
    conversation.last_message_at = msg.created_at
    conversation.save(update_fields=["last_message_at", "updated_at"])

    # Unarchive conversation for participants when a new message arrives
    ConversationParticipant.objects.filter(
        conversation=conversation, is_active=True, is_archived=True
    ).update(is_archived=False)

    if apps.is_installed("apps.notifications"):
        from apps.notifications.services import create_notification

        muted_user_ids = set(
            ConversationMute.objects.filter(
                conversation=conversation, is_muted=True
            ).values_list("user_id", flat=True)
        )
        for recipient in other_participants:
            if recipient.id not in muted_user_ids:
                create_notification(
                    recipient=recipient,
                    actor=sender,
                    category="message",
                    title=conversation.title if conversation.is_group else "New message",
                    body=(msg.body or "Sent an attachment")[:160],
                    reference_type="conversation",
                    reference_id=conversation.id,
                )

    on_message_created(msg)
    return msg


@transaction.atomic
def edit_message(user, message: Message, new_body: str) -> Message:
    ensure_participant(user, message.conversation)
    if message.sender_id != user.id:
        raise PermissionDenied("You can only edit your own messages.")
    if message.is_deleted_for_everyone:
        raise ValidationError({"message": "Cannot edit a deleted message."})
    if message.message_type == MessageTypeChoices.SYSTEM:
        raise ValidationError({"message": "System messages cannot be edited."})
    cleaned = (new_body or "").strip()
    if not cleaned:
        raise ValidationError({"body": "Updated message body cannot be empty."})

    message.body = cleaned
    message.is_edited = True
    message.edited_at = timezone.now()
    message.save(update_fields=["body", "is_edited", "edited_at", "updated_at"])

    _broadcast("broadcast_message_edited", message)
    return message


@transaction.atomic
def delete_message(user, message: Message, scope: str = "me") -> dict:
    participant = ensure_participant(user, message.conversation)
    if scope not in ("me", "everyone"):
        raise ValidationError({"scope": "Deletion scope must be 'me' or 'everyone'."})

    if scope == "me":
        MessageDeletion.objects.get_or_create(message=message, user=user)
        return {"message_id": str(message.id), "scope": "me"}

    can_delete_for_all = (
        message.sender_id == user.id
        or (message.conversation.is_group and participant.role == ParticipantRoleChoices.ADMIN)
    )
    if not can_delete_for_all:
        raise PermissionDenied("Only the sender or a group admin can delete a message for everyone.")

    if not message.is_deleted_for_everyone:
        message.is_deleted_for_everyone = True
        message.deleted_at = timezone.now()
        message.body = ""
        message.save(update_fields=["is_deleted_for_everyone", "deleted_at", "body", "updated_at"])
        message.attachments.all().delete()
        PinnedMessage.objects.filter(message=message).delete()
        _broadcast("broadcast_message_deleted", message)

    return {"message_id": str(message.id), "scope": "everyone"}


@transaction.atomic
def toggle_message_reaction(user, message: Message, emoji: str) -> dict:
    ensure_participant(user, message.conversation)
    if message.is_deleted_for_everyone:
        raise ValidationError({"message": "Cannot react to a deleted message."})
    cleaned = (emoji or "").strip()
    if not cleaned or len(cleaned) > 32:
        raise ValidationError({"emoji": "Provide a valid emoji reaction."})

    existing = MessageReaction.objects.filter(message=message, user=user, emoji=cleaned).first()
    if existing:
        existing.delete()
        action = "removed"
    else:
        MessageReaction.objects.create(message=message, user=user, emoji=cleaned)
        action = "added"

    _broadcast("broadcast_reaction", message, user, cleaned, action)
    return {"message_id": str(message.id), "emoji": cleaned, "action": action}


@transaction.atomic
def forward_message(user, source_message: Message, target_conversations: list) -> list[Message]:
    ensure_participant(user, source_message.conversation)
    if source_message.is_deleted_for_everyone:
        raise ValidationError({"message": "Cannot forward a deleted message."})
    if source_message.message_type == MessageTypeChoices.SYSTEM:
        raise ValidationError({"message": "System messages cannot be forwarded."})

    forwarded = []
    for conv in target_conversations:
        msg = send_message(
            sender=user,
            conversation=conv,
            body=source_message.body,
            message_type=source_message.message_type,
            forwarded_from=source_message,
            is_forwarded=True,
        )
        # Copy attachment references if source has attachments
        src_atts = list(source_message.attachments.all())
        if src_atts:
            MessageAttachment.objects.bulk_create(
                [
                    MessageAttachment(
                        message=msg,
                        file=att.file,
                        file_name=att.file_name,
                        file_size=att.file_size,
                    )
                    for att in src_atts
                ]
            )
        forwarded.append(msg)
    return forwarded


@transaction.atomic
def pin_message(user, message: Message) -> PinnedMessage:
    conv = message.conversation
    participant = ensure_participant(user, conv)
    if conv.is_group and participant.role != ParticipantRoleChoices.ADMIN:
        raise PermissionDenied("Only group admins can pin messages.")
    if message.is_deleted_for_everyone:
        raise ValidationError({"message": "Cannot pin a deleted message."})

    pin_obj, _ = PinnedMessage.objects.get_or_create(
        conversation=conv,
        message=message,
        defaults={"pinned_by": user},
    )
    _broadcast("broadcast_message_pinned", conv.id, message.id, True, user.id)
    return pin_obj


@transaction.atomic
def unpin_message(user, message: Message) -> bool:
    conv = message.conversation
    participant = ensure_participant(user, conv)
    if conv.is_group and participant.role != ParticipantRoleChoices.ADMIN:
        raise PermissionDenied("Only group admins can unpin messages.")

    deleted, _ = PinnedMessage.objects.filter(conversation=conv, message=message).delete()
    if deleted:
        _broadcast("broadcast_message_pinned", conv.id, message.id, False, user.id)
    return deleted > 0


def star_message(user, message: Message):
    ensure_participant(user, message.conversation)
    if message.is_deleted_for_everyone:
        raise ValidationError({"message": "Cannot star a deleted message."})
    return StarredMessage.objects.get_or_create(user=user, message=message)


def unstar_message(user, message: Message) -> bool:
    deleted, _ = StarredMessage.objects.filter(user=user, message=message).delete()
    return deleted > 0


@transaction.atomic
def mark_conversation_read(user, conversation: Conversation) -> int:
    ensure_participant(user, conversation)
    unread_messages = (
        Message.objects.filter(conversation=conversation)
        .exclude(sender=user)
        .exclude(read_statuses__user=user)
    )
    to_create = [MessageReadStatus(message=m, user=user) for m in unread_messages]
    if to_create:
        MessageReadStatus.objects.bulk_create(to_create, ignore_conflicts=True)
    return len(to_create)


def set_conversation_mute(user, conversation: Conversation, is_muted: bool) -> ConversationMute:
    ensure_participant(user, conversation)
    obj, _ = ConversationMute.objects.update_or_create(
        conversation=conversation,
        user=user,
        defaults={"is_muted": is_muted},
    )
    return obj


def set_conversation_pin(user, conversation: Conversation, is_pinned: bool) -> ConversationParticipant:
    participant = ensure_participant(user, conversation)
    participant.is_pinned = is_pinned
    participant.save(update_fields=["is_pinned", "updated_at"])
    return participant


def set_conversation_archive(user, conversation: Conversation, is_archived: bool) -> ConversationParticipant:
    participant = ensure_participant(user, conversation)
    participant.is_archived = is_archived
    participant.save(update_fields=["is_archived", "updated_at"])
    return participant


def clear_conversation_for_user(user, conversation: Conversation) -> ConversationParticipant:
    participant = ensure_participant(user, conversation)
    participant.cleared_at = timezone.now()
    participant.save(update_fields=["cleared_at", "updated_at"])
    return participant
