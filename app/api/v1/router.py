from fastapi import APIRouter

from app.api.v1.auth.router import router as auth_router
from app.api.v1.whatsapp.router import router as whatsapp_router
from app.api.v1.inbox.router import router as inbox_router
from app.api.v1.contacts.router import router as contacts_router
from app.api.v1.campaigns.router import router as campaigns_router
from app.api.v1.templates.router import router as templates_router
from app.api.v1.bot_replies.router import router as bot_replies_router
from app.api.v1.subscriptions.router import router as subscriptions_router
from app.api.v1.notifications.router import router as notifications_router
from app.api.v1.social.router import router as social_router
from app.api.v1.reviews.router import router as reviews_router
from app.api.v1.team.router import router as team_router
from app.api.v1.settings.router import router as settings_router
from app.api.v1.dashboard.router import router as dashboard_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(whatsapp_router)
api_router.include_router(inbox_router)
api_router.include_router(contacts_router)
api_router.include_router(campaigns_router)
api_router.include_router(templates_router)
api_router.include_router(bot_replies_router)
api_router.include_router(subscriptions_router)
api_router.include_router(notifications_router)
api_router.include_router(social_router)
api_router.include_router(reviews_router)
api_router.include_router(team_router)
api_router.include_router(settings_router)
api_router.include_router(dashboard_router)
