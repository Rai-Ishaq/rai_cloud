from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class WhatsAppStatusResponse(BaseModel):
    is_connected: bool
    phone_number: Optional[str]
    display_name: Optional[str]
    waba_id: Optional[str]
    phone_number_id: Optional[str]
    connected_at: Optional[datetime]

    model_config = {"from_attributes": True}


class FacebookOAuthUrlResponse(BaseModel):
    oauth_url: str


class ManualConnectRequest(BaseModel):
    phone_number_id: str
    access_token: str


class VerifyPhoneRequest(BaseModel):
    code_method: str = "SMS"  # SMS | VOICE


class ConfirmPhoneOTPRequest(BaseModel):
    code: str


class WebhookVerifyParams(BaseModel):
    hub_mode: str
    hub_challenge: str
    hub_verify_token: str
