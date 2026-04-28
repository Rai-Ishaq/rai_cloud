# Rai Cloud Backend - Quick Start

## Requirements
- Python 3.12+
- PostgreSQL 16+
- Redis 7+ (optional for now)
- Docker (recommended)

---

## Option 1: Docker (Easiest)

```bash
cd "d:/flutter projects/rai_cloud_backend"

# Copy env file
cp .env.example .env
# Edit .env with your Meta App credentials

# Start everything
docker-compose up -d

# API runs at: http://localhost:8000
# Docs at:     http://localhost:8000/docs
```

---

## Option 2: Manual Setup

```bash
cd "d:/flutter projects/rai_cloud_backend"

# 1. Create virtual environment
python -m venv venv
venv\Scripts\activate    # Windows
# source venv/bin/activate  # Mac/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Setup PostgreSQL
# Create database: rai_cloud
# Update .env with your DB credentials

# 4. Run migrations
alembic upgrade head

# 5. Start server
uvicorn app.main:app --reload --port 8000
```

---

## API Documentation
- Swagger UI: http://localhost:8000/docs
- ReDoc:       http://localhost:8000/redoc

---

## WhatsApp / Facebook Setup

1. Go to https://developers.facebook.com
2. Create a new App → Business type
3. Add "WhatsApp" product
4. Get: App ID, App Secret
5. Add to .env: META_APP_ID, META_APP_SECRET
6. Set OAuth Redirect URI in Meta App settings:
   `http://yourdomain.com/api/v1/whatsapp/facebook/callback`
7. Set Webhook URL in Meta App:
   `http://yourdomain.com/api/v1/whatsapp/webhook`
   Verify Token: value of META_VERIFY_TOKEN in .env

---

## Flutter Integration - WhatsApp Connect Flow

```
1. Flutter calls: GET /api/v1/whatsapp/facebook/oauth-url
   → Gets Facebook OAuth URL

2. Flutter opens URL in browser/webview

3. User logs into Facebook + grants permissions

4. Meta redirects to callback → backend saves account automatically

5. Meta redirects to Flutter deep link:
   raicloud://auth/facebook-callback?success=true

6. If phone not verified:
   POST /api/v1/whatsapp/verify-phone  (sends OTP)
   POST /api/v1/whatsapp/confirm-phone (verifies OTP)

7. WhatsApp is now fully connected!
```

---

## All API Endpoints

| Module | Base URL |
|--------|----------|
| Auth | /api/v1/auth |
| WhatsApp | /api/v1/whatsapp |
| Inbox | /api/v1/inbox |
| Contacts | /api/v1/contacts |
| Campaigns | /api/v1/campaigns |
| Templates | /api/v1/templates |
| Bot Replies | /api/v1/bot-replies |
| Subscriptions | /api/v1/subscriptions |
| Notifications | /api/v1/notifications |
| Social | /api/v1/social |
| Reviews | /api/v1/reviews |
| Team | /api/v1/team |
| Settings | /api/v1/settings |
| Dashboard | /api/v1/dashboard |
