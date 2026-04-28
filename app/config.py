from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional
import secrets


class Settings(BaseSettings):
    # App
    APP_NAME: str = "Rai Cloud"
    APP_ENV: str = "development"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    SECRET_KEY: str = secrets.token_urlsafe(32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:Ishaq1237@localhost:5432/rai_cloud"
    DATABASE_URL_SYNC: str = "postgresql://postgres:Ishaq1237@localhost:5432/rai_cloud"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # Meta / WhatsApp
    META_APP_ID: str = ""
    META_APP_SECRET: str = ""
    META_VERIFY_TOKEN: str = "rai_cloud_verify_token"
    META_API_VERSION: str = "v21.0"
    META_GRAPH_API_URL: str = "https://graph.facebook.com"
    FACEBOOK_OAUTH_REDIRECT_URI: str = "http://localhost:8000/api/v1/whatsapp/facebook/callback"
    FLUTTER_DEEP_LINK: str = "raicloud://auth/facebook-callback"

    # Email
    MAIL_USERNAME: str = ""
    MAIL_PASSWORD: str = ""
    MAIL_FROM: str = "noreply@raicloud.com"
    MAIL_FROM_NAME: str = "Rai Cloud"
    MAIL_SERVER: str = "smtp.gmail.com"
    MAIL_PORT: int = 587
    MAIL_STARTTLS: bool = True
    MAIL_SSL_TLS: bool = False

    # Files
    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE_MB: int = 10

    # Pricing (PKR)
    PRICE_BASIC_MONTHLY: int = 999
    PRICE_BASIC_6MONTHS: int = 5394
    PRICE_BASIC_YEARLY: int = 9590
    PRICE_STANDARD_MONTHLY: int = 2499
    PRICE_STANDARD_6MONTHS: int = 13494
    PRICE_STANDARD_YEARLY: int = 23990
    PRICE_PREMIUM_MONTHLY: int = 4999
    PRICE_PREMIUM_6MONTHS: int = 26994
    PRICE_PREMIUM_YEARLY: int = 47990
    TRIAL_HOURS: int = 36

    # JazzCash
    JAZZCASH_MERCHANT_ID: str = ""
    JAZZCASH_PASSWORD: str = ""
    JAZZCASH_INTEGRITY_SALT: str = ""
    JAZZCASH_API_URL: str = "https://sandbox.jazzcash.com.pk/ApplicationAPI/API/2.0/Purchase/DoMWalletTransaction"

    # EasyPaisa
    EASYPAISA_STORE_ID: str = ""
    EASYPAISA_HASH_KEY: str = ""
    EASYPAISA_API_URL: str = "https://easypay.easypaisa.com.pk/tpg/"

    # Binance
    BINANCE_API_KEY: str = ""
    BINANCE_API_SECRET: str = ""
    BINANCE_API_URL: str = "https://bpay.binanceapi.com"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def meta_oauth_url(self) -> str:
        scopes = "whatsapp_business_management,whatsapp_business_messaging,business_management"
        return (
            f"https://www.facebook.com/dialog/oauth"
            f"?client_id={self.META_APP_ID}"
            f"&redirect_uri={self.FACEBOOK_OAUTH_REDIRECT_URI}"
            f"&scope={scopes}"
            f"&response_type=code"
        )

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
