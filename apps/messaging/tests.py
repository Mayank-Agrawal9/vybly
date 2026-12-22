from asgiref.sync import sync_to_async
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from apps.messaging.middleware import JWTAuthMiddleware
from apps.messaging.models import (
    Conversation,
    ConversationParticipant,
    Message,
    MessageReadStatus,
    ParticipantRoleChoices,
)
from apps.messaging.routing import websocket_urlpatterns
from apps.moderation.services import block_user
from apps.profiles.models import MessagePrivacyChoices, PersonalProfile

User = get_user_model()


class MessagingTests(APITestCase):
    def setUp(self):
        self.u1 = User.objects.create_user(mobile_number="+919876540010")
        self.u2 = User.objects.create_user(mobile_number="+919876540011")
        self.u3 = User.objects.create_user(mobile_number="+919876540012")
        self.u4 = User.objects.create_user(mobile_number="+919876540013")
        PersonalProfile.objects.create(user=self.u1, username="msg_u1", full_name="Alice")
        PersonalProfile.objects.create(user=self.u2, username="msg_u2", full_name="Bob")
        PersonalProfile.objects.create(
            user=self.u3, username="msg_u3", allow_messages_from=MessagePrivacyChoices.NONE
        )
        PersonalProfile.objects.create(user=self.u4, username="msg_u4", full_name="Charlie")

    def test_conversation_permissions_unread_counts_and_privacy(self):
        self.client.force_authenticate(user=self.u1)

        # u3 does not allow messages
        blocked_privacy = self.client.post(
            "/api/v1/inbox/conversations/",
            {"participant_ids": [str(self.u3.id)]},
            format="json",
        )
        self.assertEqual(blocked_privacy.status_code, status.HTTP_403_FORBIDDEN)

        # Start conversation with u2
        conv_resp = self.client.post(
            "/api/v1/inbox/conversations/",
            {"participant_ids": [str(self.u2.id)]},
            format="json",
        )
        self.assertEqual(conv_resp.status_code, status.HTTP_201_CREATED)
        conv_id = conv_resp.data["data"]["id"]

        # u1 sends message
        msg_resp = self.client.post(
            f"/api/v1/inbox/conversations/{conv_id}/messages/",
            {"body": "Hey! Going to Chhappan tonight?"},
        )
        self.assertEqual(msg_resp.status_code, status.HTTP_201_CREATED)

        # Non-participant u3 cannot access conversation or messages
        self.client.force_authenticate(user=self.u3)
        intrude = self.client.get(f"/api/v1/inbox/conversations/{conv_id}/messages/")
        self.assertEqual(intrude.status_code, status.HTTP_403_FORBIDDEN)

        # u2 sees unread_count == 1 and marks read
        self.client.force_authenticate(user=self.u2)
        inbox = self.client.get("/api/v1/inbox/")
        self.assertEqual(inbox.data["data"][0]["unread_count"], 1)

        read_resp = self.client.post(f"/api/v1/inbox/conversations/{conv_id}/read/")
        self.assertEqual(read_resp.data["data"]["marked_read_count"], 1)

    def test_group_creation_admin_controls_invite_link_and_leave_promotion(self):
        self.client.force_authenticate(user=self.u1)
        grp_resp = self.client.post(
            "/api/v1/inbox/groups/",
            {
                "title": "Indore Foodies",
                "description": "Weekend food trails",
                "participant_ids": [str(self.u2.id)],
            },
            format="json",
        )
        self.assertEqual(grp_resp.status_code, status.HTTP_201_CREATED)
        grp_id = grp_resp.data["data"]["id"]
        self.assertTrue(grp_resp.data["data"]["is_group"])

        # Add u4 as member
        add_resp = self.client.post(
            f"/api/v1/inbox/conversations/{grp_id}/members/",
            {"participant_ids": [str(self.u4.id)]},
            format="json",
        )
        self.assertEqual(add_resp.status_code, status.HTTP_201_CREATED)

        # Enable admin-only send
        patch_resp = self.client.patch(
            f"/api/v1/inbox/conversations/{grp_id}/",
            {"only_admins_can_send": True},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(patch_resp.data["data"]["only_admins_can_send"])

        # Non-admin u2 cannot send when only_admins_can_send=True
        self.client.force_authenticate(user=self.u2)
        member_send = self.client.post(
            f"/api/v1/inbox/conversations/{grp_id}/messages/",
            {"body": "Can I post?"},
        )
        self.assertEqual(member_send.status_code, status.HTTP_403_FORBIDDEN)

        # Admin u1 generates invite link, removes u4, then u4 joins back via invite link
        self.client.force_authenticate(user=self.u1)
        inv_resp = self.client.post(f"/api/v1/inbox/conversations/{grp_id}/invite-link/")
        self.assertEqual(inv_resp.status_code, status.HTTP_200_OK)
        token = inv_resp.data["data"]["invite_link_token"]

        rem_resp = self.client.delete(f"/api/v1/inbox/conversations/{grp_id}/members/{self.u4.id}/")
        self.assertEqual(rem_resp.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.u4)
        join_resp = self.client.post(f"/api/v1/inbox/groups/join/{token}/")
        self.assertEqual(join_resp.status_code, status.HTTP_200_OK)

        # Admin u1 leaves -> u2 (oldest remaining member) is auto-promoted to admin
        self.client.force_authenticate(user=self.u1)
        leave_resp = self.client.post(f"/api/v1/inbox/conversations/{grp_id}/leave/")
        self.assertEqual(leave_resp.status_code, status.HTTP_200_OK)
        u2_part = ConversationParticipant.objects.get(conversation_id=grp_id, user=self.u2)
        self.assertEqual(u2_part.role, ParticipantRoleChoices.ADMIN)

    def test_rich_messaging_reply_edit_react_forward_pin_star_delete_and_inbox_org(self):
        self.client.force_authenticate(user=self.u1)
        conv1_id = self.client.post(
            "/api/v1/inbox/conversations/", {"participant_ids": [str(self.u2.id)]}, format="json"
        ).data["data"]["id"]
        conv2_id = self.client.post(
            "/api/v1/inbox/conversations/", {"participant_ids": [str(self.u4.id)]}, format="json"
        ).data["data"]["id"]

        m1 = self.client.post(
            f"/api/v1/inbox/conversations/{conv1_id}/messages/",
            {"body": "Original message"},
        ).data["data"]
        m1_id = m1["id"]

        # Reply to m1
        m2_resp = self.client.post(
            f"/api/v1/inbox/conversations/{conv1_id}/messages/",
            {"body": "Replying to you", "reply_to": m1_id},
        )
        self.assertEqual(m2_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(m2_resp.data["data"]["reply_to_detail"]["id"], m1_id)

        # Edit m1
        edit_resp = self.client.patch(
            f"/api/v1/inbox/messages/{m1_id}/",
            {"body": "Edited message"},
        )
        self.assertEqual(edit_resp.status_code, status.HTTP_200_OK)
        self.assertTrue(edit_resp.data["data"]["is_edited"])
        self.assertEqual(edit_resp.data["data"]["body"], "Edited message")

        # React & Star & Pin
        self.client.force_authenticate(user=self.u2)
        react_resp = self.client.post(f"/api/v1/inbox/messages/{m1_id}/react/", {"emoji": "❤️"})
        self.assertEqual(react_resp.data["data"]["action"], "added")

        star_resp = self.client.post(f"/api/v1/inbox/messages/{m1_id}/star/")
        self.assertEqual(star_resp.status_code, status.HTTP_201_CREATED)
        starred_list = self.client.get("/api/v1/inbox/starred/")
        self.assertEqual(len(starred_list.data["data"]), 1)

        pin_msg_resp = self.client.post(f"/api/v1/inbox/messages/{m1_id}/pin/")
        self.assertEqual(pin_msg_resp.status_code, status.HTTP_201_CREATED)

        # Mark read and check read-by
        self.client.post(f"/api/v1/inbox/conversations/{conv1_id}/read/")
        read_by = self.client.get(f"/api/v1/inbox/messages/{m1_id}/read-by/")
        self.assertEqual(len(read_by.data["data"]), 1)

        # Search inside chat
        search_resp = self.client.get(f"/api/v1/inbox/conversations/{conv1_id}/messages/?q=Edited")
        self.assertEqual(len(search_resp.data["data"]), 1)

        # Forward m1 to conv2 as u1
        self.client.force_authenticate(user=self.u1)
        fwd_resp = self.client.post(
            f"/api/v1/inbox/messages/{m1_id}/forward/",
            {"conversation_ids": [conv2_id]},
            format="json",
        )
        self.assertEqual(fwd_resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(fwd_resp.data["data"][0]["is_forwarded"])

        # Pin & Archive & Clear conversation
        self.client.post(f"/api/v1/inbox/conversations/{conv1_id}/pin/", {"is_pinned": True})
        self.client.post(f"/api/v1/inbox/conversations/{conv1_id}/archive/", {"is_archived": True})
        archived_inbox = self.client.get("/api/v1/inbox/?archived=true")
        self.assertEqual(len(archived_inbox.data["data"]), 1)

        # Delete m1 for everyone
        del_resp = self.client.delete(f"/api/v1/inbox/messages/{m1_id}/?scope=everyone")
        self.assertEqual(del_resp.status_code, status.HTTP_200_OK)
        msg_obj = Message.objects.get(id=m1_id)
        self.assertTrue(msg_obj.is_deleted_for_everyone)
        self.assertEqual(msg_obj.body, "")


@override_settings(
    CHANNEL_LAYERS={
        "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
    }
)
class LiveChatWebSocketTests(TransactionTestCase):
    def setUp(self):
        self.u1 = User.objects.create_user(mobile_number="+919876541001")
        self.u2 = User.objects.create_user(mobile_number="+919876541002")
        self.outsider = User.objects.create_user(mobile_number="+919876541003")
        PersonalProfile.objects.create(user=self.u1, username="live_u1")
        PersonalProfile.objects.create(user=self.u2, username="live_u2")
        PersonalProfile.objects.create(user=self.outsider, username="live_outsider")

        self.conv = Conversation.objects.create(created_by=self.u1)
        ConversationParticipant.objects.create(conversation=self.conv, user=self.u1)
        ConversationParticipant.objects.create(conversation=self.conv, user=self.u2)

        self.token_u1 = str(AccessToken.for_user(self.u1))
        self.token_u2 = str(AccessToken.for_user(self.u2))
        self.token_outsider = str(AccessToken.for_user(self.outsider))
        self.app = JWTAuthMiddleware(URLRouter(websocket_urlpatterns))

    async def test_unauthenticated_and_non_participant_rejected(self):
        anon = WebsocketCommunicator(self.app, f"/ws/chat/{self.conv.id}/")
        connected, code = await anon.connect()
        self.assertFalse(connected)
        self.assertEqual(code, 4401)

        outsider_comm = WebsocketCommunicator(
            self.app, f"/ws/chat/{self.conv.id}/?token={self.token_outsider}"
        )
        connected2, code2 = await outsider_comm.connect()
        self.assertFalse(connected2)
        self.assertEqual(code2, 4403)

    async def test_live_chat_messaging_edit_react_delete_typing_and_read(self):
        c1 = WebsocketCommunicator(self.app, f"/ws/chat/{self.conv.id}/?token={self.token_u1}")
        c2 = WebsocketCommunicator(self.app, f"/ws/chat/{self.conv.id}/?token={self.token_u2}")
        inbox2 = WebsocketCommunicator(self.app, f"/ws/inbox/?token={self.token_u2}")

        ok1, _ = await c1.connect()
        ok2, _ = await c2.connect()
        ok_in, _ = await inbox2.connect()
        self.assertTrue(ok1 and ok2 and ok_in)

        await c1.receive_json_from()
        await c2.receive_json_from()
        await inbox2.receive_json_from()

        # Typing indicator
        await c1.send_json_to({"type": "typing.start"})
        typing_evt = await c2.receive_json_from()
        self.assertEqual(typing_evt["type"], "chat.typing")
        self.assertTrue(typing_evt["is_typing"])

        # Send message
        await c1.send_json_to({"type": "message.send", "body": "Meet at Sarafa at 9 PM!"})
        msg1 = await c1.receive_json_from()
        msg2 = await c2.receive_json_from()
        in_msg = await inbox2.receive_json_from()
        self.assertEqual(msg1["type"], "chat.message")
        self.assertEqual(msg2["message"]["body"], "Meet at Sarafa at 9 PM!")
        self.assertEqual(in_msg["type"], "inbox.message")
        msg_id = msg1["message"]["id"]

        # Edit message over WS
        await c1.send_json_to({"type": "message.edit", "message_id": msg_id, "body": "Meet at 9:30 PM!"})
        edit1 = await c1.receive_json_from()
        edit2 = await c2.receive_json_from()
        self.assertEqual(edit1["type"], "chat.message_edited")
        self.assertEqual(edit2["message"]["body"], "Meet at 9:30 PM!")
        self.assertTrue(edit2["message"]["is_edited"])

        # Reaction toggle over WS
        await c2.send_json_to({"type": "reaction.toggle", "message_id": msg_id, "emoji": "🔥"})
        rx1 = await c1.receive_json_from()
        rx2 = await c2.receive_json_from()
        self.assertEqual(rx1["type"], "chat.reaction")
        self.assertEqual(rx2["emoji"], "🔥")
        self.assertEqual(rx2["action"], "added")

        # Read receipt
        await c2.send_json_to({"type": "message.read"})
        read_evt1 = await c1.receive_json_from()
        await c2.receive_json_from()
        self.assertEqual(read_evt1["type"], "chat.read")
        self.assertEqual(read_evt1["marked_read_count"], 1)

        # Delete for everyone over WS
        await c1.send_json_to({"type": "message.delete", "message_id": msg_id, "scope": "everyone"})
        del1 = await c1.receive_json_from()
        del2 = await c2.receive_json_from()
        self.assertEqual(del1["type"], "chat.message_deleted")
        self.assertEqual(del2["message_id"], msg_id)

        # REST message creation also fans out live
        def _send_via_rest():
            client = APIClient()
            client.force_authenticate(user=self.u1)
            return client.post(
                f"/api/v1/inbox/conversations/{self.conv.id}/messages/",
                {"body": "Sent via REST, received live!"},
            )

        rest_resp = await sync_to_async(_send_via_rest)()
        self.assertEqual(rest_resp.status_code, status.HTTP_201_CREATED)
        live_from_rest = await c2.receive_json_from()
        self.assertEqual(live_from_rest["type"], "chat.message")
        self.assertEqual(live_from_rest["message"]["body"], "Sent via REST, received live!")

        await c1.disconnect()
        await c2.disconnect()
        await inbox2.disconnect()

    async def test_blocked_user_cannot_connect_to_live_chat(self):
        await sync_to_async(block_user)(self.u1, self.u2, "Blocked")
        c2 = WebsocketCommunicator(self.app, f"/ws/chat/{self.conv.id}/?token={self.token_u2}")
        connected, code = await c2.connect()
        self.assertFalse(connected)
        self.assertEqual(code, 4403)
