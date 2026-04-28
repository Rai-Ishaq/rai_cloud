"""
Processes incoming WhatsApp webhook events.
- Incoming messages → save to DB + trigger bot replies
- Status updates → update message delivery status
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime, timezone
from loguru import logger
import re

from app.models.whatsapp import WhatsAppAccount
from app.models.inbox import Conversation, Message, MessageType, MessageStatus
from app.models.bot_reply import BotReply, MatchType
from app.services.meta_api_service import MetaAPIService
from app.core.security import decrypt_token


class WhatsAppService:

    @staticmethod
    async def process_webhook(payload: dict, db: AsyncSession):
        try:
            for entry in payload.get("entry", []):
                for change in entry.get("changes", []):
                    value = change.get("value", {})
                    phone_number_id = value.get("metadata", {}).get("phone_number_id")

                    if not phone_number_id:
                        continue

                    # Find WhatsApp account by phone_number_id
                    result = await db.execute(
                        select(WhatsAppAccount).where(
                            WhatsAppAccount.phone_number_id == phone_number_id
                        )
                    )
                    wa = result.scalar_one_or_none()
                    if not wa:
                        logger.warning(f"Unknown phone_number_id: {phone_number_id}")
                        continue

                    # Handle incoming messages
                    for msg in value.get("messages", []):
                        await WhatsAppService._handle_incoming_message(db, wa, msg)

                    # Handle status updates
                    for status in value.get("statuses", []):
                        await WhatsAppService._handle_status_update(db, status)

            await db.commit()
        except Exception as e:
            logger.error(f"Webhook processing error: {e}")
            await db.rollback()

    @staticmethod
    async def _handle_incoming_message(db: AsyncSession, wa: WhatsAppAccount, msg: dict):
        from_wa_id = msg.get("from")
        wa_message_id = msg.get("id")
        timestamp = datetime.fromtimestamp(int(msg.get("timestamp", 0)), tz=timezone.utc)

        # Find or create conversation
        result = await db.execute(
            select(Conversation).where(
                Conversation.user_id == wa.user_id,
                Conversation.contact_wa_id == from_wa_id,
            )
        )
        conversation = result.scalar_one_or_none()

        # Extract message content
        msg_type_str = msg.get("type", "text")
        content = None
        media_url = None
        media_mime_type = None
        media_filename = None

        if msg_type_str == "text":
            content = msg.get("text", {}).get("body", "")
            msg_type = MessageType.text
        elif msg_type_str == "image":
            media_id = msg.get("image", {}).get("id")
            media_mime_type = msg.get("image", {}).get("mime_type")
            content = msg.get("image", {}).get("caption")
            msg_type = MessageType.image
            if media_id and wa.fb_access_token:
                token = decrypt_token(wa.fb_access_token)
                media_url = await MetaAPIService.get_media_url(media_id, token)
        elif msg_type_str == "audio":
            media_id = msg.get("audio", {}).get("id")
            media_mime_type = msg.get("audio", {}).get("mime_type")
            msg_type = MessageType.audio
            if media_id and wa.fb_access_token:
                token = decrypt_token(wa.fb_access_token)
                media_url = await MetaAPIService.get_media_url(media_id, token)
        elif msg_type_str == "video":
            media_id = msg.get("video", {}).get("id")
            content = msg.get("video", {}).get("caption")
            msg_type = MessageType.video
            if media_id and wa.fb_access_token:
                token = decrypt_token(wa.fb_access_token)
                media_url = await MetaAPIService.get_media_url(media_id, token)
        elif msg_type_str == "document":
            media_id = msg.get("document", {}).get("id")
            media_filename = msg.get("document", {}).get("filename")
            content = msg.get("document", {}).get("caption")
            msg_type = MessageType.document
            if media_id and wa.fb_access_token:
                token = decrypt_token(wa.fb_access_token)
                media_url = await MetaAPIService.get_media_url(media_id, token)
        else:
            msg_type = MessageType.text
            content = f"[{msg_type_str} message]"

        # Get contact name from contacts in webhook
        contact_name = None
        # (Meta sends contacts array in some webhooks)

        if not conversation:
            conversation = Conversation(
                user_id=wa.user_id,
                whatsapp_account_id=wa.id,
                contact_wa_id=from_wa_id,
                contact_phone=f"+{from_wa_id}",
                contact_name=contact_name,
                last_message=content or f"[{msg_type_str}]",
                last_message_at=timestamp,
                unread_count=1,
            )
            db.add(conversation)
            await db.flush()
        else:
            conversation.last_message = content or f"[{msg_type_str}]"
            conversation.last_message_at = timestamp
            conversation.unread_count = (conversation.unread_count or 0) + 1

        message = Message(
            conversation_id=conversation.id,
            wa_message_id=wa_message_id,
            content=content,
            msg_type=msg_type,
            media_url=media_url,
            media_mime_type=media_mime_type,
            media_filename=media_filename,
            is_from_me=False,
            status=MessageStatus.delivered,
            wa_timestamp=timestamp,
        )
        db.add(message)
        await db.flush()

        # Mark as read
        if wa.fb_access_token and wa.phone_number_id:
            token = decrypt_token(wa.fb_access_token)
            await MetaAPIService.mark_message_read(wa.phone_number_id, token, wa_message_id)

        # Trigger bot reply
        if content and wa.fb_access_token and wa.phone_number_id:
            await WhatsAppService._trigger_bot_reply(
                db, wa, from_wa_id, content, conversation.id
            )

    @staticmethod
    async def _handle_status_update(db: AsyncSession, status_obj: dict):
        wa_message_id = status_obj.get("id")
        status_str = status_obj.get("status")

        status_map = {
            "sent": MessageStatus.sent,
            "delivered": MessageStatus.delivered,
            "read": MessageStatus.read,
            "failed": MessageStatus.failed,
        }
        new_status = status_map.get(status_str)
        if new_status and wa_message_id:
            await db.execute(
                update(Message)
                .where(Message.wa_message_id == wa_message_id)
                .values(status=new_status)
            )

    @staticmethod
    async def _trigger_bot_reply(
        db: AsyncSession, wa: WhatsAppAccount, to: str, incoming_text: str, conversation_id: int
    ):
        result = await db.execute(
            select(BotReply).where(
                BotReply.user_id == wa.user_id,
                BotReply.is_active == True,
            )
        )
        rules = result.scalars().all()

        for rule in rules:
            matched = False
            keyword = rule.keyword.lower()
            text = incoming_text.lower()

            if rule.match_type == MatchType.exact:
                matched = text == keyword
            elif rule.match_type == MatchType.contains:
                matched = keyword in text
            elif rule.match_type == MatchType.starts_with:
                matched = text.startswith(keyword)
            elif rule.match_type == MatchType.regex:
                try:
                    matched = bool(re.search(rule.keyword, incoming_text, re.IGNORECASE))
                except re.error:
                    pass

            if matched:
                token = decrypt_token(wa.fb_access_token)
                try:
                    wa_resp = await MetaAPIService.send_text_message(
                        wa.phone_number_id, token, to, rule.reply_content or ""
                    )
                    # Save bot reply as outgoing message
                    bot_msg = Message(
                        conversation_id=conversation_id,
                        wa_message_id=wa_resp.get("messages", [{}])[0].get("id"),
                        content=rule.reply_content,
                        msg_type=MessageType.text,
                        is_from_me=True,
                        status=MessageStatus.sent,
                    )
                    db.add(bot_msg)

                    # Increment trigger count
                    await db.execute(
                        update(BotReply)
                        .where(BotReply.id == rule.id)
                        .values(trigger_count=BotReply.trigger_count + 1)
                    )
                    await db.flush()
                except Exception as e:
                    logger.error(f"Bot reply send failed: {e}")
                break  # Only first matching rule fires

    @staticmethod
    async def send_message(
        db: AsyncSession,
        wa: WhatsAppAccount,
        conversation: Conversation,
        content: str,
        quoted_wa_message_id: str | None = None,
    ) -> Message:
        token = decrypt_token(wa.fb_access_token)
        resp = await MetaAPIService.send_text_message(
            wa.phone_number_id, token, conversation.contact_wa_id, content, quoted_wa_message_id
        )
        wa_message_id = resp.get("messages", [{}])[0].get("id")

        message = Message(
            conversation_id=conversation.id,
            wa_message_id=wa_message_id,
            content=content,
            msg_type=MessageType.text,
            is_from_me=True,
            status=MessageStatus.sent,
        )
        db.add(message)

        conversation.last_message = content
        conversation.last_message_at = datetime.now(timezone.utc)

        await db.flush()
        return message
