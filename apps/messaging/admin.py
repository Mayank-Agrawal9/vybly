from django.contrib import admin

from apps.messaging.models import (
    Conversation,
    ConversationMute,
    ConversationParticipant,
    Message,
    MessageAttachment,
    MessageDeletion,
    MessageReaction,
    MessageReadStatus,
    PinnedMessage,
    StarredMessage,
)


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation_type", "is_group", "title", "created_by", "last_message_at", "created_at")
    list_filter = ("conversation_type", "is_group")


admin.site.register(ConversationParticipant)
admin.site.register(Message)
admin.site.register(MessageAttachment)
admin.site.register(MessageReadStatus)
admin.site.register(MessageReaction)
admin.site.register(MessageDeletion)
admin.site.register(PinnedMessage)
admin.site.register(StarredMessage)
admin.site.register(ConversationMute)
