"""
Meta Graph API service.
Handles: Facebook OAuth, WhatsApp Business API, messaging, webhooks.
"""
import httpx
from typing import Optional, Any
from loguru import logger
from app.config import settings


GRAPH = settings.META_GRAPH_API_URL
API_VERSION = settings.META_API_VERSION


class MetaAPIService:

    # ─── OAuth ────────────────────────────────────────────────────────────────

    @staticmethod
    def get_oauth_url(state: str) -> str:
        """Generate Facebook OAuth URL for WhatsApp Business permissions."""
        scopes = ",".join([
            "whatsapp_business_management",
            "whatsapp_business_messaging",
            "business_management",
        ])
        return (
            f"https://www.facebook.com/dialog/oauth"
            f"?client_id={settings.META_APP_ID}"
            f"&redirect_uri={settings.FACEBOOK_OAUTH_REDIRECT_URI}"
            f"&scope={scopes}"
            f"&response_type=code"
            f"&state={state}"
        )

    @staticmethod
    async def exchange_code_for_token(code: str) -> dict:
        """Exchange OAuth code for short-lived user access token."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GRAPH}/oauth/access_token",
                params={
                    "client_id": settings.META_APP_ID,
                    "client_secret": settings.META_APP_SECRET,
                    "redirect_uri": settings.FACEBOOK_OAUTH_REDIRECT_URI,
                    "code": code,
                },
            )
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    async def get_long_lived_token(short_token: str) -> dict:
        """Exchange short-lived token for long-lived token (60 days)."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GRAPH}/oauth/access_token",
                params={
                    "grant_type": "fb_exchange_token",
                    "client_id": settings.META_APP_ID,
                    "client_secret": settings.META_APP_SECRET,
                    "fb_exchange_token": short_token,
                },
            )
            resp.raise_for_status()
            return resp.json()

    # ─── User & Business ──────────────────────────────────────────────────────

    @staticmethod
    async def get_fb_user_info(access_token: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GRAPH}/{API_VERSION}/me",
                params={"fields": "id,name,email", "access_token": access_token},
            )
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    async def get_whatsapp_business_accounts(access_token: str) -> list[dict]:
        """Get all WhatsApp Business Accounts accessible by this user."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GRAPH}/{API_VERSION}/me/businesses",
                params={"access_token": access_token},
            )
            resp.raise_for_status()
            businesses = resp.json().get("data", [])

            wabas = []
            for biz in businesses:
                waba_resp = await client.get(
                    f"{GRAPH}/{API_VERSION}/{biz['id']}/owned_whatsapp_business_accounts",
                    params={"access_token": access_token},
                )
                if waba_resp.status_code == 200:
                    for waba in waba_resp.json().get("data", []):
                        wabas.append(waba)
            return wabas

    @staticmethod
    async def get_phone_numbers(waba_id: str, access_token: str) -> list[dict]:
        """Get all phone numbers under a WABA."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GRAPH}/{API_VERSION}/{waba_id}/phone_numbers",
                params={
                    "fields": "id,display_phone_number,verified_name,status",
                    "access_token": access_token,
                },
            )
            resp.raise_for_status()
            return resp.json().get("data", [])

    @staticmethod
    async def get_phone_number_info(phone_number_id: str, access_token: str) -> dict:
        """Get phone number details by Phone Number ID."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GRAPH}/{API_VERSION}/{phone_number_id}",
                params={
                    "fields": "id,display_phone_number,verified_name,status",
                    "access_token": access_token,
                },
            )
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    async def get_waba_id_for_phone(phone_number_id: str, access_token: str) -> Optional[str]:
        """Get WABA ID that owns a given phone number."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GRAPH}/{API_VERSION}/{phone_number_id}",
                params={"fields": "id,whatsapp_business_account", "access_token": access_token},
            )
            if resp.status_code == 200:
                data = resp.json()
                waba = data.get("whatsapp_business_account", {})
                return waba.get("id")
            return None

    @staticmethod
    async def get_system_access_token(waba_id: str, access_token: str) -> str:
        """
        Get a system user access token for the WABA.
        In production this requires a System User configured in Meta Business Manager.
        For now we use the long-lived user token.
        """
        return access_token

    # ─── Webhook ──────────────────────────────────────────────────────────────

    @staticmethod
    async def register_webhook(waba_id: str, access_token: str, webhook_url: str) -> bool:
        """Subscribe the WABA to webhook events."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{GRAPH}/{API_VERSION}/{waba_id}/subscribed_apps",
                params={"access_token": access_token},
                json={"subscribed_fields": ["messages", "message_deliveries", "message_reads"]},
            )
            if resp.status_code not in (200, 201):
                logger.warning(f"Webhook register failed: {resp.text}")
                return False

            # Set the callback URL on the app subscription
            app_resp = await client.post(
                f"{GRAPH}/{API_VERSION}/{settings.META_APP_ID}/subscriptions",
                params={"access_token": f"{settings.META_APP_ID}|{settings.META_APP_SECRET}"},
                json={
                    "object": "whatsapp_business_account",
                    "callback_url": webhook_url,
                    "verify_token": settings.META_VERIFY_TOKEN,
                    "fields": "messages,message_deliveries,message_reads",
                    "include_values": True,
                },
            )
            logger.info(f"App subscription: {app_resp.status_code} {app_resp.text}")
            return True

    # ─── Messaging ────────────────────────────────────────────────────────────

    @staticmethod
    async def send_text_message(
        phone_number_id: str,
        access_token: str,
        to: str,
        text: str,
        reply_to_wa_id: Optional[str] = None,
    ) -> dict:
        payload: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
        if reply_to_wa_id:
            payload["context"] = {"message_id": reply_to_wa_id}

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{GRAPH}/{API_VERSION}/{phone_number_id}/messages",
                headers={"Authorization": f"Bearer {access_token}"},
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    async def send_media_message(
        phone_number_id: str,
        access_token: str,
        to: str,
        media_type: str,  # image | video | audio | document
        media_url: str,
        caption: Optional[str] = None,
    ) -> dict:
        media_obj: dict[str, Any] = {"link": media_url}
        if caption:
            media_obj["caption"] = caption

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": media_type,
            media_type: media_obj,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{GRAPH}/{API_VERSION}/{phone_number_id}/messages",
                headers={"Authorization": f"Bearer {access_token}"},
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    async def send_template_message(
        phone_number_id: str,
        access_token: str,
        to: str,
        template_name: str,
        language_code: str = "en",
        components: Optional[list] = None,
    ) -> dict:
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
                "components": components or [],
            },
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{GRAPH}/{API_VERSION}/{phone_number_id}/messages",
                headers={"Authorization": f"Bearer {access_token}"},
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    async def mark_message_read(phone_number_id: str, access_token: str, wa_message_id: str) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{GRAPH}/{API_VERSION}/{phone_number_id}/messages",
                headers={"Authorization": f"Bearer {access_token}"},
                json={
                    "messaging_product": "whatsapp",
                    "status": "read",
                    "message_id": wa_message_id,
                },
            )
            return resp.status_code == 200

    # ─── Phone Number Verification ────────────────────────────────────────────

    @staticmethod
    async def request_phone_otp(phone_number_id: str, access_token: str, code_method: str = "SMS") -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{GRAPH}/{API_VERSION}/{phone_number_id}/request_code",
                headers={"Authorization": f"Bearer {access_token}"},
                json={"code_method": code_method, "language": "en"},
            )
            return resp.status_code == 200

    @staticmethod
    async def verify_phone_otp(phone_number_id: str, access_token: str, code: str) -> bool:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{GRAPH}/{API_VERSION}/{phone_number_id}/verify_code",
                headers={"Authorization": f"Bearer {access_token}"},
                json={"code": code},
            )
            return resp.status_code == 200

    # ─── Media Download ───────────────────────────────────────────────────────

    @staticmethod
    async def get_media_url(media_id: str, access_token: str) -> Optional[str]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{GRAPH}/{API_VERSION}/{media_id}",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if resp.status_code == 200:
                return resp.json().get("url")
            return None

    @staticmethod
    async def download_media(media_url: str, access_token: str) -> bytes:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                media_url,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.content
