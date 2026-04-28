from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.models.subscription import SubscriptionPlan, SubscriptionStatus, BillingDuration, PaymentMethod


class StartTrialRequest(BaseModel):
    pass  # no body needed


class SelectPlanRequest(BaseModel):
    plan: SubscriptionPlan
    billing_duration: BillingDuration
    payment_method: PaymentMethod


class SubmitPaymentRequest(BaseModel):
    plan: SubscriptionPlan
    billing_duration: BillingDuration
    payment_method: PaymentMethod
    transaction_id: str
    amount: int
    proof_url: Optional[str] = None


class SubscriptionResponse(BaseModel):
    id: int
    plan: Optional[SubscriptionPlan]
    status: SubscriptionStatus
    billing_duration: Optional[BillingDuration]
    payment_method: Optional[PaymentMethod]
    amount: Optional[int]
    trial_started_at: Optional[datetime]
    trial_ends_at: Optional[datetime]
    started_at: Optional[datetime]
    expires_at: Optional[datetime]
    is_active: bool
    days_remaining: Optional[int]
    created_at: datetime

    model_config = {"from_attributes": True}

    @property
    def is_active(self) -> bool:  # type: ignore
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        if self.status == SubscriptionStatus.trial:
            return self.trial_ends_at is not None and self.trial_ends_at > now
        if self.status == SubscriptionStatus.active:
            return self.expires_at is None or self.expires_at > now
        return False


class PlanPriceResponse(BaseModel):
    plan: SubscriptionPlan
    billing_duration: BillingDuration
    price_pkr: int
    discount_percent: int
