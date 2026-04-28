import os, uuid, shutil
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime, timezone, timedelta
from typing import List

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.models.subscription import Subscription, SubscriptionStatus, SubscriptionPlan, BillingDuration
from app.schemas.subscription import (
    SubscriptionResponse, StartTrialRequest, SubmitPaymentRequest,
    PlanPriceResponse,
)
from app.config import settings

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])

PRICE_MAP = {
    (SubscriptionPlan.basic, BillingDuration.monthly): settings.PRICE_BASIC_MONTHLY,
    (SubscriptionPlan.basic, BillingDuration.six_months): settings.PRICE_BASIC_6MONTHS,
    (SubscriptionPlan.basic, BillingDuration.yearly): settings.PRICE_BASIC_YEARLY,
    (SubscriptionPlan.standard, BillingDuration.monthly): settings.PRICE_STANDARD_MONTHLY,
    (SubscriptionPlan.standard, BillingDuration.six_months): settings.PRICE_STANDARD_6MONTHS,
    (SubscriptionPlan.standard, BillingDuration.yearly): settings.PRICE_STANDARD_YEARLY,
    (SubscriptionPlan.premium, BillingDuration.monthly): settings.PRICE_PREMIUM_MONTHLY,
    (SubscriptionPlan.premium, BillingDuration.six_months): settings.PRICE_PREMIUM_6MONTHS,
    (SubscriptionPlan.premium, BillingDuration.yearly): settings.PRICE_PREMIUM_YEARLY,
}

DISCOUNT_MAP = {
    BillingDuration.monthly: 0,
    BillingDuration.six_months: 10,
    BillingDuration.yearly: 20,
}

DURATION_DAYS = {
    BillingDuration.monthly: 30,
    BillingDuration.six_months: 180,
    BillingDuration.yearly: 365,
}


def _build_response(sub: Subscription) -> dict:
    now = datetime.now(timezone.utc)
    is_active = False
    days_remaining = None

    if sub.status == SubscriptionStatus.trial and sub.trial_ends_at:
        if sub.trial_ends_at > now:
            is_active = True
            diff = sub.trial_ends_at - now
            days_remaining = max(0, diff.days)
    elif sub.status == SubscriptionStatus.active and sub.expires_at:
        if sub.expires_at > now:
            is_active = True
            diff = sub.expires_at - now
            days_remaining = max(0, diff.days)

    return {
        **{c.key: getattr(sub, c.key) for c in sub.__table__.columns},
        "is_active": is_active,
        "days_remaining": days_remaining,
    }


@router.get("/current", response_model=SubscriptionResponse)
async def get_current_subscription(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Subscription).where(Subscription.user_id == current_user.id))
    sub = result.scalar_one_or_none()
    if not sub:
        raise HTTPException(status_code=404, detail="No subscription found")
    return _build_response(sub)


@router.get("/prices", response_model=List[PlanPriceResponse])
async def get_prices(current_user: User = Depends(get_current_user)):
    prices = []
    for (plan, duration), price in PRICE_MAP.items():
        prices.append(PlanPriceResponse(
            plan=plan,
            billing_duration=duration,
            price_pkr=price,
            discount_percent=DISCOUNT_MAP[duration],
        ))
    return prices


@router.post("/trial", response_model=SubscriptionResponse)
async def start_trial(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Subscription).where(Subscription.user_id == current_user.id))
    sub = result.scalar_one_or_none()

    if not sub:
        sub = Subscription(user_id=current_user.id)
        db.add(sub)

    if sub.trial_started_at:
        raise HTTPException(status_code=400, detail="Trial already used")

    now = datetime.now(timezone.utc)
    sub.status = SubscriptionStatus.trial
    sub.trial_started_at = now
    sub.trial_ends_at = now + timedelta(hours=settings.TRIAL_HOURS)
    await db.flush()
    return _build_response(sub)


@router.post("/upload-proof")
async def upload_payment_proof(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    ext = os.path.splitext(file.filename or "proof.jpg")[1].lower()
    filename = f"proof_{uuid.uuid4()}{ext}"
    path = os.path.join(settings.UPLOAD_DIR, "proofs", filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    base_url = settings.FACEBOOK_OAUTH_REDIRECT_URI.split("/api")[0]
    return {"url": f"{base_url}/uploads/proofs/{filename}"}


@router.post("/submit-payment", response_model=SubscriptionResponse)
async def submit_payment(
    body: SubmitPaymentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Subscription).where(Subscription.user_id == current_user.id))
    sub = result.scalar_one_or_none()
    if not sub:
        sub = Subscription(user_id=current_user.id)
        db.add(sub)

    expected_price = PRICE_MAP.get((body.plan, body.billing_duration))
    if not expected_price:
        raise HTTPException(status_code=400, detail="Invalid plan/duration")

    sub.plan = body.plan
    sub.billing_duration = body.billing_duration
    sub.payment_method = body.payment_method
    sub.amount = body.amount
    sub.transaction_id = body.transaction_id
    sub.payment_proof_url = body.proof_url
    sub.status = SubscriptionStatus.pending  # Admin approves manually
    await db.flush()
    return _build_response(sub)
