from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.layers import get_channel_layer
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.messaging.models import Conversation, ConversationParticipant, Message
from apps.messaging.services import (
    delete_message,
    edit_message,
    mark_conversation_read,
    send_message,
    toggle_message_reaction,
)
from apps.profiles.services import are_users_blocked


def chat_group_name(conversation_id) -> str:
    return f"chat_{conversation_id}"


def inbox_group_name(user_id) -> str:
    return f"inbox_{user_id}"


def serialize_realtime_message(message) -> dict:
    profile = getattr(message.sender, "personal_profile", None)
    attachments = [
        {
            "id": str(att.id),
            "file": att.file.url if att.file else "",
            "file_name": att.file_name,
            "file_size": att.file_size,
        }
        for att in message.attachments.all()
    ]
    reply_preview = None
    if message.reply_to:
        reply_profile = getattr(message.reply_to.sender, "personal_profile", None)
        reply_preview = {
            "id": str(message.reply_to_id),
            "sender_id": str(message.reply_to.sender_id),
            "sender_username": reply_profile.username if reply_profile else None,
            "body": "" if message.reply_to.is_deleted_for_everyone else message.reply_to.body[:120],
            "is_deleted_for_everyone": message.reply_to.is_deleted_for_everyone,
        }

    return {
        "id": str(message.id),
        "conversation_id": str(message.conversation_id),
        "sender_id": str(message.sender_id),
        "sender_username": profile.username if profile else None,
        "message_type": message.message_type,
        "body": message.body,
        "reply_to": reply_preview,
        "is_forwarded": message.is_forwarded,
        "is_edited": message.is_edited,
        "is_deleted_for_everyone": message.is_deleted_for_everyone,
        "attachments": attachments,
        "created_at": message.created_at.isoformat(),
    }


def _send_to_active_inboxes(conversation_id, event: dict):
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    participant_ids = list(
        ConversationParticipant.objects.filter(
            conversation_id=conversation_id,
            is_active=True,
        ).values_list("user_id", flat=True)
    )
    for uid in participant_ids:
        async_to_sync(channel_layer.group_send)(inbox_group_name(uid), event)


def broadcast_message_created(message):
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    payload = serialize_realtime_message(message)
    async_to_sync(channel_layer.group_send)(
        chat_group_name(message.conversation_id),
        {"type": "chat.message", "message": payload},
    )
    _send_to_active_inboxes(
        message.conversation_id,
        {"type": "inbox.message", "message": payload},
    )


def broadcast_message_edited(message):
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    payload = serialize_realtime_message(message)
    async_to_sync(channel_layer.group_send)(
        chat_group_name(message.conversation_id),
        {"type": "chat.message_edited", "message": payload},
    )


def broadcast_message_deleted(message):
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    async_to_sync(channel_layer.group_send)(
        chat_group_name(message.conversation_id),
        {
            "type": "chat.message_deleted",
            "conversation_id": str(message.conversation_id),
            "message_id": str(message.id),
            "deleted_at": message.deleted_at.isoformat() if message.deleted_at else None,
        },
    )


def broadcast_reaction(message, user, emoji: str, action: str):
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    async_to_sync(channel_layer.group_send)(
        chat_group_name(message.conversation_id),
        {
            "type": "chat.reaction",
            "conversation_id": str(message.conversation_id),
            "message_id": str(message.id),
            "user_id": str(user.id),
            "emoji": emoji,
            "action": action,
        },
    )


def broadcast_message_pinned(conversation_id, message_id, is_pinned: bool, actor_id):
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    async_to_sync(channel_layer.group_send)(
        chat_group_name(conversation_id),
        {
            "type": "chat.message_pinned",
            "conversation_id": str(conversation_id),
            "message_id": str(message_id),
            "is_pinned": is_pinned,
            "actor_id": str(actor_id),
        },
    )


def broadcast_group_updated(conversation):
    channel_layer = get_channel_layer()
    if not channel_layer:
        return
    async_to_sync(channel_layer.group_send)(
        chat_group_name(conversation.id),
        {
            "type": "chat.group_updated",
            "conversation_id": str(conversation.id),
            "title": conversation.title,
            "description": conversation.description,
            "only_admins_can_send": conversation.only_admins_can_send,
            "only_admins_can_edit_info": conversation.only_admins_can_edit_info,
        },
    )


@database_sync_to_async
def _can_join_conversation(user, conversation_id: str) -> bool:
    conv = Conversation.objects.filter(id=conversation_id).first()
    if not conv:
        return False
    is_participant = ConversationParticipant.objects.filter(
        conversation=conv, user=user, is_active=True
    ).exists()
    if not is_participant:
        return False

    if not conv.is_group:
        others = [
            p.user
            for p in conv.participants.select_related("user").filter(is_active=True)
            if p.user_id != user.id
        ]
        return not any(are_users_blocked(user, other) for other in others)
    return True


@database_sync_to_async
def _send_chat_message(user, conversation_id: str, body: str, reply_to_id: str = None):
    conv = Conversation.objects.get(id=conversation_id)
    reply_msg = None
    if reply_to_id:
        reply_msg = Message.objects.filter(id=reply_to_id, conversation=conv).first()
        if not reply_msg:
            raise ValidationError({"reply_to": "Reply target message not found in this conversation."})
    msg = send_message(sender=user, conversation=conv, body=body, reply_to=reply_msg)
    return serialize_realtime_message(msg)


@database_sync_to_async
def _edit_chat_message(user, conversation_id: str, message_id: str, body: str):
    msg = Message.objects.filter(id=message_id, conversation_id=conversation_id).first()
    if not msg:
        raise ValidationError({"message_id": "Message not found."})
    return edit_message(user, msg, body)


@database_sync_to_async
def _delete_chat_message(user, conversation_id: str, message_id: str, scope: str):
    msg = Message.objects.filter(id=message_id, conversation_id=conversation_id).first()
    if not msg:
        raise ValidationError({"message_id": "Message not found."})
    return delete_message(user, msg, scope=scope)


@database_sync_to_async
def _toggle_chat_reaction(user, conversation_id: str, message_id: str, emoji: str):
    msg = Message.objects.filter(id=message_id, conversation_id=conversation_id).first()
    if not msg:
        raise ValidationError({"message_id": "Message not found."})
    return toggle_message_reaction(user, msg, emoji)


@database_sync_to_async
def _mark_read(user, conversation_id: str) -> int:
    conv = Conversation.objects.get(id=conversation_id)
    return mark_conversation_read(user, conv)


class ChatConsumer(AsyncJsonWebsocketConsumer):
    """
    Real-time WebSocket room for 1-on-1 and Group Conversations.
    Supports sending messages, replies, edits, deletions, emoji reactions,
    typing indicators, read receipts, pin events, and group updates.
    """

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated or getattr(user, "is_suspended", False):
            await self.close(code=4401)
            return

        self.conversation_id = str(self.scope["url_route"]["kwargs"]["conversation_id"])
        allowed = await _can_join_conversation(user, self.conversation_id)
        if not allowed:
            await self.close(code=4403)
            return

        self.user = user
        self.group_name = chat_group_name(self.conversation_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json(
            {
                "type": "connection.established",
                "conversation_id": self.conversation_id,
                "user_id": str(self.user.id),
            }
        )

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        action = content.get("type")

        try:
            if action == "message.send":
                await _send_chat_message(
                    self.user,
                    self.conversation_id,
                    content.get("body", ""),
                    reply_to_id=content.get("reply_to"),
                )

            elif action == "message.edit":
                await _edit_chat_message(
                    self.user,
                    self.conversation_id,
                    content.get("message_id"),
                    content.get("body", ""),
                )

            elif action == "message.delete":
                await _delete_chat_message(
                    self.user,
                    self.conversation_id,
                    content.get("message_id"),
                    scope=content.get("scope", "me"),
                )

            elif action == "reaction.toggle":
                await _toggle_chat_reaction(
                    self.user,
                    self.conversation_id,
                    content.get("message_id"),
                    content.get("emoji", ""),
                )

            elif action in ("typing.start", "typing.stop"):
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        "type": "chat.typing",
                        "conversation_id": self.conversation_id,
                        "user_id": str(self.user.id),
                        "is_typing": action == "typing.start",
                    },
                )

            elif action == "message.read":
                marked_count = await _mark_read(self.user, self.conversation_id)
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        "type": "chat.read",
                        "conversation_id": self.conversation_id,
                        "user_id": str(self.user.id),
                        "marked_read_count": marked_count,
                        "read_at": timezone.now().isoformat(),
                    },
                )

            else:
                await self.send_json({"type": "error", "detail": f"Unsupported action type: {action}"})

        except (ValidationError, PermissionDenied) as exc:
            await self.send_json({"type": "error", "detail": str(exc.detail)})

    async def chat_message(self, event):
        await self.send_json({"type": "chat.message", "message": event["message"]})

    async def chat_message_edited(self, event):
        await self.send_json({"type": "chat.message_edited", "message": event["message"]})

    async def chat_message_deleted(self, event):
        await self.send_json(
            {
                "type": "chat.message_deleted",
                "conversation_id": event["conversation_id"],
                "message_id": event["message_id"],
                "deleted_at": event["deleted_at"],
            }
        )

    async def chat_reaction(self, event):
        await self.send_json(
            {
                "type": "chat.reaction",
                "conversation_id": event["conversation_id"],
                "message_id": event["message_id"],
                "user_id": event["user_id"],
                "emoji": event["emoji"],
                "action": event["action"],
            }
        )

    async def chat_message_pinned(self, event):
        await self.send_json(
            {
                "type": "chat.message_pinned",
                "conversation_id": event["conversation_id"],
                "message_id": event["message_id"],
                "is_pinned": event["is_pinned"],
                "actor_id": event["actor_id"],
            }
        )

    async def chat_group_updated(self, event):
        await self.send_json(
            {
                "type": "chat.group_updated",
                "conversation_id": event["conversation_id"],
                "title": event["title"],
                "description": event["description"],
                "only_admins_can_send": event["only_admins_can_send"],
                "only_admins_can_edit_info": event["only_admins_can_edit_info"],
            }
        )

    async def chat_typing(self, event):
        if event["user_id"] != str(self.user.id):
            await self.send_json(
                {
                    "type": "chat.typing",
                    "conversation_id": event["conversation_id"],
                    "user_id": event["user_id"],
                    "is_typing": event["is_typing"],
                }
            )

    async def chat_read(self, event):
        await self.send_json(
            {
                "type": "chat.read",
                "conversation_id": event["conversation_id"],
                "user_id": event["user_id"],
                "marked_read_count": event["marked_read_count"],
                "read_at": event["read_at"],
            }
        )


class InboxConsumer(AsyncJsonWebsocketConsumer):
    """
    Personal user WebSocket stream delivering real-time message updates
    across all conversations the user participates in.
    """

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated or getattr(user, "is_suspended", False):
            await self.close(code=4401)
            return

        self.user = user
        self.group_name = inbox_group_name(self.user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send_json({"type": "inbox.connected", "user_id": str(self.user.id)})

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def inbox_message(self, event):
        await self.send_json({"type": "inbox.message", "message": event["message"]})
