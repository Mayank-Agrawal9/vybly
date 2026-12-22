from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.common.permissions import IsNotSuspended
from apps.common.responses import success_response
from apps.messaging.models import (
    Conversation,
    Message,
    MessageAttachment,
    MessageReadStatus,
    PinnedMessage,
    StarredMessage,
)
from apps.messaging.serializers import (
    ConversationArchiveSerializer,
    ConversationCreateSerializer,
    ConversationMuteSerializer,
    ConversationParticipantDetailSerializer,
    ConversationPinSerializer,
    ConversationSerializer,
    GroupAddMembersSerializer,
    GroupCreateSerializer,
    GroupMemberRoleSerializer,
    GroupUpdateSerializer,
    MessageAttachmentSerializer,
    MessageCreateSerializer,
    MessageEditSerializer,
    MessageForwardSerializer,
    MessageReactionSerializer,
    MessageReadReceiptSerializer,
    MessageSerializer,
    PinnedMessageSerializer,
    StarredMessageSerializer,
)
from apps.messaging.services import (
    add_group_members,
    clear_conversation_for_user,
    create_group_conversation,
    delete_message,
    edit_message,
    ensure_participant,
    forward_message,
    generate_group_invite_link,
    get_or_create_context_conversation,
    join_group_by_invite_token,
    leave_group_conversation,
    mark_conversation_read,
    pin_message,
    remove_group_member,
    revoke_group_invite_link,
    send_message,
    set_conversation_archive,
    set_conversation_mute,
    set_conversation_pin,
    set_group_member_role,
    star_message,
    toggle_message_reaction,
    unpin_message,
    unstar_message,
    update_group_conversation,
)

User = get_user_model()


class InboxListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = ConversationSerializer
    filterset_fields = ["conversation_type", "is_group"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Conversation.objects.none()
        archived_param = self.request.query_params.get("archived", "false").lower()
        is_archived = archived_param == "true"

        return (
            Conversation.objects.prefetch_related(
                "participants__user__personal_profile", "mutes", "messages", "pinned_messages"
            )
            .filter(
                participants__user=self.request.user,
                participants__is_active=True,
                participants__is_archived=is_archived,
            )
            .distinct()
            .order_by("-participants__is_pinned", "-last_message_at", "-created_at")
        )


class ConversationCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=ConversationCreateSerializer, summary="Create or fetch a conversation")
    def post(self, request):
        serializer = ConversationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        conv = get_or_create_context_conversation(
            initiator=request.user,
            participants=data["participant_ids"],
            conversation_type=data["conversation_type"],
            title=data.get("title", ""),
            business=data.get("business"),
            opportunity=data.get("opportunity"),
            event=data.get("event"),
            plan=data.get("plan"),
        )
        return success_response(
            data=ConversationSerializer(conv, context={"request": request}).data,
            message="Conversation ready.",
            status_code=status.HTTP_201_CREATED,
        )


class GroupCreateAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(request=GroupCreateSerializer, summary="Create a WhatsApp/Instagram-style group chat")
    def post(self, request):
        serializer = GroupCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        group = create_group_conversation(
            creator=request.user,
            title=data["title"],
            participants=data["participant_ids"],
            description=data.get("description", ""),
            avatar=data.get("avatar"),
            only_admins_can_send=data.get("only_admins_can_send", False),
            only_admins_can_edit_info=data.get("only_admins_can_edit_info", True),
        )
        return success_response(
            data=ConversationSerializer(group, context={"request": request}).data,
            message="Group chat created successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class GroupJoinByInviteAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Join a group chat using its invite link token")
    def post(self, request, token):
        conv = join_group_by_invite_token(request.user, token)
        return success_response(
            data=ConversationSerializer(conv, context={"request": request}).data,
            message="Joined group chat successfully.",
        )


class ConversationDetailAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(summary="Retrieve conversation details")
    def get(self, request, id):
        conv = get_object_or_404(
            Conversation.objects.prefetch_related(
                "participants__user__personal_profile", "mutes", "messages", "pinned_messages"
            ),
            id=id,
        )
        ensure_participant(request.user, conv)
        return success_response(
            data=ConversationSerializer(conv, context={"request": request}).data,
            message="Conversation retrieved successfully.",
        )

    @extend_schema(request=GroupUpdateSerializer, summary="Update group chat details and permissions")
    def patch(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        serializer = GroupUpdateSerializer(conv, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_group_conversation(request.user, conv, serializer.validated_data)
        return success_response(
            data=ConversationSerializer(updated, context={"request": request}).data,
            message="Group updated successfully.",
        )


class GroupMembersAddAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=GroupAddMembersSerializer, summary="Add members to a group chat (admin only)")
    def post(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        serializer = GroupAddMembersSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        participants = add_group_members(request.user, conv, serializer.validated_data["participant_ids"])
        return success_response(
            data=ConversationParticipantDetailSerializer(participants, many=True).data,
            message="Members added to group.",
            status_code=status.HTTP_201_CREATED,
        )


class GroupMemberRemoveAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Remove a member from a group chat (admin only)")
    def delete(self, request, id, user_id):
        conv = get_object_or_404(Conversation, id=id)
        target_user = get_object_or_404(User, id=user_id)
        remove_group_member(request.user, conv, target_user)
        return success_response(data={}, message="Member removed from group.")


class GroupMemberRoleAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=GroupMemberRoleSerializer, summary="Promote or demote a group member (admin only)")
    def post(self, request, id, user_id):
        conv = get_object_or_404(Conversation, id=id)
        target_user = get_object_or_404(User, id=user_id)
        serializer = GroupMemberRoleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        participant = set_group_member_role(
            request.user, conv, target_user, serializer.validated_data["role"]
        )
        return success_response(
            data=ConversationParticipantDetailSerializer(participant).data,
            message="Member role updated.",
        )


class GroupLeaveAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Leave a group chat")
    def post(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        leave_group_conversation(request.user, conv)
        return success_response(data={}, message="You left the group chat.")


class GroupInviteLinkAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Generate or reset group invite link (admin only)")
    def post(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        token = generate_group_invite_link(request.user, conv)
        return success_response(
            data={"invite_link_token": token, "join_path": f"/api/v1/inbox/groups/join/{token}/"},
            message="Group invite link generated.",
        )

    @extend_schema(summary="Revoke group invite link (admin only)")
    def delete(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        revoke_group_invite_link(request.user, conv)
        return success_response(data={}, message="Group invite link revoked.")


class ConversationMessagesListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_conversation(self):
        conv = get_object_or_404(Conversation, id=self.kwargs["id"])
        return conv, ensure_participant(self.request.user, conv)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Message.objects.none()
        conv, participant = self.get_conversation()
        qs = (
            Message.objects.select_related(
                "sender__personal_profile", "reply_to__sender__personal_profile"
            )
            .prefetch_related("attachments", "read_statuses", "reactions", "starred_by", "pins")
            .filter(conversation=conv)
            .exclude(user_deletions__user=self.request.user)
        )
        if participant.cleared_at:
            qs = qs.filter(created_at__gt=participant.cleared_at)
        q = self.request.query_params.get("q", "").strip()
        if q:
            qs = qs.filter(Q(body__icontains=q) & Q(is_deleted_for_everyone=False))
        return qs

    def get_serializer_class(self):
        if self.request.method == "POST":
            return MessageCreateSerializer
        return MessageSerializer

    def create(self, request, *args, **kwargs):
        conv, _ = self.get_conversation()
        serializer = MessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attachments = request.FILES.getlist("attachments") or serializer.validated_data.get("attachments", [])

        reply_to = None
        reply_to_id = serializer.validated_data.get("reply_to")
        if reply_to_id:
            reply_to = Message.objects.filter(id=reply_to_id, conversation=conv).first()
            if not reply_to:
                raise ValidationError({"reply_to": "Replied message not found in this conversation."})

        msg = send_message(
            sender=request.user,
            conversation=conv,
            body=serializer.validated_data.get("body", ""),
            attachments=attachments,
            reply_to=reply_to,
            message_type=serializer.validated_data.get("message_type", "text"),
        )
        return success_response(
            data=MessageSerializer(msg, context={"request": request}).data,
            message="Message sent successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class MessageDetailActionAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=MessageEditSerializer, summary="Edit a sent message")
    def patch(self, request, id):
        msg = get_object_or_404(Message, id=id)
        serializer = MessageEditSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = edit_message(request.user, msg, serializer.validated_data["body"])
        return success_response(
            data=MessageSerializer(updated, context={"request": request}).data,
            message="Message updated successfully.",
        )

    @extend_schema(summary="Delete a message ('?scope=me' or '?scope=everyone')")
    def delete(self, request, id):
        msg = get_object_or_404(Message, id=id)
        scope = request.query_params.get("scope", "me")
        result = delete_message(request.user, msg, scope=scope)
        return success_response(data=result, message=f"Message deleted ({scope}).")


class MessageReactAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=MessageReactionSerializer, summary="Toggle an emoji reaction on a message")
    def post(self, request, id):
        msg = get_object_or_404(Message, id=id)
        serializer = MessageReactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        res = toggle_message_reaction(request.user, msg, serializer.validated_data["emoji"])
        return success_response(data=res, message=f"Reaction {res['action']}.")


class MessageForwardAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=MessageForwardSerializer, summary="Forward a message to one or more conversations")
    def post(self, request, id):
        msg = get_object_or_404(Message, id=id)
        serializer = MessageForwardSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        targets = list(Conversation.objects.filter(id__in=serializer.validated_data["conversation_ids"]))
        if len(targets) != len(set(serializer.validated_data["conversation_ids"])):
            raise ValidationError({"conversation_ids": "One or more target conversations were not found."})
        forwarded = forward_message(request.user, msg, targets)
        return success_response(
            data=MessageSerializer(forwarded, many=True, context={"request": request}).data,
            message="Message forwarded successfully.",
            status_code=status.HTTP_201_CREATED,
        )


class MessagePinAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Pin a message in its conversation")
    def post(self, request, id):
        msg = get_object_or_404(Message, id=id)
        pin_obj = pin_message(request.user, msg)
        return success_response(
            data=PinnedMessageSerializer(pin_obj, context={"request": request}).data,
            message="Message pinned.",
            status_code=status.HTTP_201_CREATED,
        )

    @extend_schema(summary="Unpin a message from its conversation")
    def delete(self, request, id):
        msg = get_object_or_404(Message, id=id)
        unpin_message(request.user, msg)
        return success_response(data={}, message="Message unpinned.")


class MessageStarAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Star a message for the current user")
    def post(self, request, id):
        msg = get_object_or_404(Message, id=id)
        starred, created = star_message(request.user, msg)
        return success_response(
            data={"starred": True, "starred_id": str(starred.id)},
            message="Message starred." if created else "Message already starred.",
            status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(summary="Unstar a message")
    def delete(self, request, id):
        msg = get_object_or_404(Message, id=id)
        unstar_message(request.user, msg)
        return success_response(data={"starred": False}, message="Message unstarred.")


class MessageReadByListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = MessageReadReceiptSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return MessageReadStatus.objects.none()
        msg = get_object_or_404(Message, id=self.kwargs["id"])
        ensure_participant(self.request.user, msg.conversation)
        return (
            MessageReadStatus.objects.select_related("user__personal_profile")
            .filter(message=msg)
            .exclude(user=msg.sender)
            .order_by("read_at")
        )


class StarredMessagesListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = StarredMessageSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return StarredMessage.objects.none()
        return (
            StarredMessage.objects.select_related("message__sender__personal_profile")
            .prefetch_related("message__attachments", "message__reactions", "message__read_statuses")
            .filter(user=self.request.user, message__is_deleted_for_everyone=False)
        )


class ConversationPinnedListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = PinnedMessageSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return PinnedMessage.objects.none()
        conv = get_object_or_404(Conversation, id=self.kwargs["id"])
        ensure_participant(self.request.user, conv)
        return PinnedMessage.objects.select_related("message__sender__personal_profile").filter(
            conversation=conv
        )


class ConversationMediaListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]
    serializer_class = MessageAttachmentSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return MessageAttachment.objects.none()
        conv = get_object_or_404(Conversation, id=self.kwargs["id"])
        participant = ensure_participant(self.request.user, conv)
        qs = MessageAttachment.objects.filter(
            message__conversation=conv,
            message__is_deleted_for_everyone=False,
        ).exclude(message__user_deletions__user=self.request.user)
        if participant.cleared_at:
            qs = qs.filter(message__created_at__gt=participant.cleared_at)
        return qs.order_by("-created_at")


class ConversationReadAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Mark all unread messages in conversation as read")
    def post(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        marked = mark_conversation_read(request.user, conv)
        return success_response(
            data={"marked_read_count": marked},
            message="Conversation marked as read.",
        )


class ConversationMuteAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=ConversationMuteSerializer, summary="Mute or unmute a conversation")
    def post(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        serializer = ConversationMuteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        mute = set_conversation_mute(request.user, conv, serializer.validated_data["is_muted"])
        return success_response(
            data={"conversation_id": str(conv.id), "is_muted": mute.is_muted},
            message="Conversation mute status updated.",
        )


class ConversationPinAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=ConversationPinSerializer, summary="Pin or unpin a conversation in inbox")
    def post(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        serializer = ConversationPinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        p = set_conversation_pin(request.user, conv, serializer.validated_data["is_pinned"])
        return success_response(
            data={"conversation_id": str(conv.id), "is_pinned": p.is_pinned},
            message="Conversation pin status updated.",
        )


class ConversationArchiveAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(request=ConversationArchiveSerializer, summary="Archive or unarchive a conversation")
    def post(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        serializer = ConversationArchiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        p = set_conversation_archive(request.user, conv, serializer.validated_data["is_archived"])
        return success_response(
            data={"conversation_id": str(conv.id), "is_archived": p.is_archived},
            message="Conversation archive status updated.",
        )


class ConversationClearAPIView(APIView):
    permission_classes = [IsAuthenticated, IsNotSuspended]

    @extend_schema(summary="Clear conversation history for current user")
    def post(self, request, id):
        conv = get_object_or_404(Conversation, id=id)
        p = clear_conversation_for_user(request.user, conv)
        return success_response(
            data={"conversation_id": str(conv.id), "cleared_at": p.cleared_at},
            message="Conversation cleared.",
        )
