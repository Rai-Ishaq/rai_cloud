"""
WhatsApp Business API + Facebook OAuth router.

Flow:
  1. GET  /whatsapp/facebook/oauth-url   → returns Facebook login URL
  2. GET  /whatsapp/facebook/callback    → Meta redirects here after user grants permissions
                                          → exchanges code → gets WABA + phone numbers → saves to DB
                                          → redirects to Flutter deep link
  3. POST /whatsapp/verify-phone         → request OTP on phone number via Meta
  4. POST /whatsapp/confirm-phone        → verify OTP → mark account as active
  5. GET  /whatsapp/status               → connection status
  6. DELETE /whatsapp/disconnect         → remove connection
  7. GET  /whatsapp/webhook              → Meta webhook verification
  8. POST /whatsapp/webhook              → Meta webhook events (messages, status updates)
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, BackgroundTasks
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime, timezone
import json, secrets

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.whatsapp import WhatsAppAccount
from app.models.settings import UserSettings
from app.services.meta_api_service import MetaAPIService
from app.services.whatsapp_service import WhatsAppService
from app.core.security import encrypt_token, decrypt_token
from app.schemas.whatsapp import (
    WhatsAppStatusResponse, FacebookOAuthUrlResponse,
    ManualConnectRequest, VerifyPhoneRequest, ConfirmPhoneOTPRequest,
)
from app.config import settings

router = APIRouter(prefix="/whatsapp", tags=["WhatsApp"])


# ─── 1. Get Facebook OAuth URL ────────────────────────────────────────────────

@router.get("/facebook/oauth-url", response_model=FacebookOAuthUrlResponse)
async def get_oauth_url(current_user: User = Depends(get_current_user)):
    # state encodes user_id so we know who to save the account for
    state = encrypt_token(str(current_user.id))
    url = MetaAPIService.get_oauth_url(state)
    return {"oauth_url": url}


# ─── 2. Facebook OAuth Callback ───────────────────────────────────────────────

@router.get("/facebook/callback")
async def facebook_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    # Decode user_id from state
    try:
        user_id = int(decrypt_token(state))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")

    # Step 1: Exchange code for short-lived token
    token_data = await MetaAPIService.exchange_code_for_token(code)
    short_token = token_data.get("access_token")
    if not short_token:
        raise HTTPException(status_code=400, detail="Failed to get access token from Meta")

    # Step 2: Get long-lived token
    ll_data = await MetaAPIService.get_long_lived_token(short_token)
    long_token = ll_data.get("access_token", short_token)

    # Step 3: Get FB user info
    fb_user = await MetaAPIService.get_fb_user_info(long_token)
    fb_user_id = fb_user.get("id")

    # Step 4: Get WhatsApp Business Accounts
    wabas = await MetaAPIService.get_whatsapp_business_accounts(long_token)

    waba_id = None
    phone_number_id = None
    phone_number = None
    display_name = None

    if wabas:
        waba_id = wabas[0].get("id")
        # Get phone numbers under first WABA
        phones = await MetaAPIService.get_phone_numbers(waba_id, long_token)
        if phones:
            phone_number_id = phones[0].get("id")
            phone_number = phones[0].get("display_phone_number")
            display_name = phones[0].get("verified_name")

    # Step 5: Save/update WhatsApp account in DB
    result = await db.execute(
        select(WhatsAppAccount).where(WhatsAppAccount.user_id == user_id)
    )
    wa_account = result.scalar_one_or_none()

    if wa_account:
        wa_account.fb_user_id = fb_user_id
        wa_account.fb_access_token = encrypt_token(long_token)
        wa_account.waba_id = waba_id
        wa_account.phone_number_id = phone_number_id
        wa_account.phone_number = phone_number
        wa_account.display_name = display_name
        wa_account.is_active = False  # activated after phone OTP verification
        wa_account.connected_at = datetime.now(timezone.utc)
    else:
        wa_account = WhatsAppAccount(
            user_id=user_id,
            fb_user_id=fb_user_id,
            fb_access_token=encrypt_token(long_token),
            waba_id=waba_id,
            phone_number_id=phone_number_id,
            phone_number=phone_number,
            display_name=display_name,
            is_active=False,  # activated after phone OTP verification
            connected_at=datetime.now(timezone.utc),
        )
        db.add(wa_account)

    await db.flush()

    # Step 6: Register webhook if WABA found
    if waba_id and not wa_account.webhook_registered:
        webhook_url = f"{settings.FACEBOOK_OAUTH_REDIRECT_URI.rsplit('/api', 1)[0]}/api/v1/whatsapp/webhook"
        registered = await MetaAPIService.register_webhook(waba_id, long_token, webhook_url)
        if registered:
            wa_account.webhook_registered = True

    await db.commit()

    # Step 7: Redirect to Flutter deep link
    deep_link = f"{settings.FLUTTER_DEEP_LINK}?success=true&has_number={phone_number_id is not None}"
    return RedirectResponse(url=deep_link)


# ─── Manual Connect ───────────────────────────────────────────────────────────

@router.post("/manual-connect")
async def manual_connect(
    body: ManualConnectRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Connect using Phone Number ID + Access Token directly."""
    try:
        phone_info = await MetaAPIService.get_phone_number_info(body.phone_number_id, body.access_token)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid Phone Number ID or Access Token. Verify on Meta Developer Console.")

    phone_number = phone_info.get("display_phone_number")
    display_name = phone_info.get("verified_name")

    # Try to get WABA ID
    waba_id = await MetaAPIService.get_waba_id_for_phone(body.phone_number_id, body.access_token)

    result = await db.execute(
        select(WhatsAppAccount).where(WhatsAppAccount.user_id == current_user.id)
    )
    wa_account = result.scalar_one_or_none()

    if wa_account:
        wa_account.phone_number_id = body.phone_number_id
        wa_account.phone_number = phone_number
        wa_account.display_name = display_name
        wa_account.waba_id = waba_id
        wa_account.fb_access_token = encrypt_token(body.access_token)
        wa_account.is_active = True
        wa_account.connected_at = datetime.now(timezone.utc)
    else:
        wa_account = WhatsAppAccount(
            user_id=current_user.id,
            phone_number_id=body.phone_number_id,
            phone_number=phone_number,
            display_name=display_name,
            waba_id=waba_id,
            fb_access_token=encrypt_token(body.access_token),
            is_active=True,
            connected_at=datetime.now(timezone.utc),
        )
        db.add(wa_account)

    await db.flush()

    return {
        "message": "WhatsApp connected successfully!",
        "phone_number": phone_number,
        "display_name": display_name,
        "waba_id": waba_id,
        "phone_number_id": body.phone_number_id,
    }


# ─── 3. Request OTP for phone number verification ─────────────────────────────

@router.post("/verify-phone")
async def verify_phone(
    body: VerifyPhoneRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(WhatsAppAccount).where(WhatsAppAccount.user_id == current_user.id)
    )
    wa = result.scalar_one_or_none()
    if not wa or not wa.phone_number_id:
        raise HTTPException(status_code=400, detail="WhatsApp account not connected")

    token = decrypt_token(wa.fb_access_token)
    ok = await MetaAPIService.request_phone_otp(wa.phone_number_id, token, body.code_method)
    if not ok:
        raise HTTPException(status_code=400, detail="Failed to send OTP. Check Meta dashboard.")
    return {"message": "OTP sent to your WhatsApp number.", "success": True}


# ─── 4. Confirm phone OTP ─────────────────────────────────────────────────────

@router.post("/confirm-phone")
async def confirm_phone(
    body: ConfirmPhoneOTPRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(WhatsAppAccount).where(WhatsAppAccount.user_id == current_user.id)
    )
    wa = result.scalar_one_or_none()
    if not wa or not wa.phone_number_id:
        raise HTTPException(status_code=400, detail="WhatsApp account not connected")

    token = decrypt_token(wa.fb_access_token)
    ok = await MetaAPIService.verify_phone_otp(wa.phone_number_id, token, body.code)
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid OTP code")

    wa.is_active = True
    await db.flush()
    return {"message": "Phone number verified. WhatsApp is now connected!", "success": True}


# ─── 5. Status ────────────────────────────────────────────────────────────────

@router.get("/status", response_model=WhatsAppStatusResponse)
async def get_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(WhatsAppAccount).where(WhatsAppAccount.user_id == current_user.id)
    )
    wa = result.scalar_one_or_none()
    if not wa:
        return WhatsAppStatusResponse(
            is_connected=False,
            phone_number=None,
            display_name=None,
            waba_id=None,
            phone_number_id=None,
            connected_at=None,
        )
    return WhatsAppStatusResponse(
        is_connected=wa.is_active,
        phone_number=wa.phone_number,
        display_name=wa.display_name,
        waba_id=wa.waba_id,
        phone_number_id=wa.phone_number_id,
        connected_at=wa.connected_at,
    )


# ─── 6. Disconnect ────────────────────────────────────────────────────────────

@router.delete("/disconnect")
async def disconnect(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        update(WhatsAppAccount)
        .where(WhatsAppAccount.user_id == current_user.id)
        .values(is_active=False, fb_access_token=None, phone_number_id=None)
    )
    return {"message": "WhatsApp disconnected.", "success": True}


# ─── 7. Webhook Verification (GET) ────────────────────────────────────────────

@router.get("/webhook")
async def webhook_verify(
    hub_mode: str = Query(alias="hub.mode", default=""),
    hub_challenge: str = Query(alias="hub.challenge", default=""),
    hub_verify_token: str = Query(alias="hub.verify_token", default=""),
):
    if hub_mode == "subscribe" and hub_verify_token == settings.META_VERIFY_TOKEN:
        return int(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


# ─── 8. Webhook Events (POST) ─────────────────────────────────────────────────

@router.post("/webhook", status_code=200)
async def webhook_events(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    payload = await request.json()
    background_tasks.add_task(WhatsAppService.process_webhook, payload, db)
    return {"status": "ok"}
