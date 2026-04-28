from sqlalchemy import String, Boolean, DateTime, Text, Integer, ForeignKey, Enum as SAEnum, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional
import enum

from app.database import Base


class SubscriptionPlan(str, enum.Enum):
    basic = "basic"
    standard = "standard"
    premium = "premium"


class SubscriptionStatus(str, enum.Enum):
    trial = "trial"
    active = "active"
    pending = "pending"
    expired = "expired"
    cancelled = "cancelled"


class BillingDuration(str, enum.Enum):
    monthly = "monthly"
    six_months = "six_months"
    yearly = "yearly"


class PaymentMethod(str, enum.Enum):
    jazzcash = "jazzcash"
    easypaisa = "easypaisa"
    binance = "binance"
    google_play = "google_play"


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)

    plan: Mapped[Optional[SubscriptionPlan]] = mapped_column(SAEnum(SubscriptionPlan), nullable=True)
    status: Mapped[SubscriptionStatus] = mapped_column(SAEnum(SubscriptionStatus), default=SubscriptionStatus.pending)
    billing_duration: Mapped[Optional[BillingDuration]] = mapped_column(SAEnum(BillingDuration), nullable=True)
    payment_method: Mapped[Optional[PaymentMethod]] = mapped_column(SAEnum(PaymentMethod), nullable=True)

    amount: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)          # PKR
    transaction_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    payment_proof_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Trial
    trial_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    trial_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Paid plan
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped["User"] = relationship("User", back_populates="subscription")
