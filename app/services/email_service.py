from loguru import logger
from app.config import settings


def _get_mail_conf():
    from fastapi_mail import ConnectionConfig
    return ConnectionConfig(
        MAIL_USERNAME=settings.MAIL_USERNAME,
        MAIL_PASSWORD=settings.MAIL_PASSWORD,
        MAIL_FROM=settings.MAIL_FROM,
        MAIL_FROM_NAME="Rai Cloud",
        MAIL_PORT=settings.MAIL_PORT,
        MAIL_SERVER=settings.MAIL_SERVER,
        MAIL_STARTTLS=settings.MAIL_STARTTLS,
        MAIL_SSL_TLS=settings.MAIL_SSL_TLS,
        USE_CREDENTIALS=True,
    )


class EmailService:

    @staticmethod
    async def send_otp_email(to_email: str, otp_code: str, subject: str) -> bool:
        logger.info(f"[EMAIL] To: {to_email} | Subject: {subject} | OTP: {otp_code}")

        if not settings.MAIL_USERNAME:
            logger.warning("[EMAIL] MAIL_USERNAME not set — skipping real send")
            return True

        try:
            from fastapi_mail import FastMail, MessageSchema, MessageType

            body = f"""
            <div style="font-family: Arial, sans-serif; max-width: 480px; margin: auto; padding: 32px; border-radius: 12px; border: 1px solid #e0e0e0;">
                <h2 style="color: #075E54; margin-bottom: 8px;">Rai Cloud</h2>
                <p style="color: #555; font-size: 15px;">Your verification code is:</p>
                <div style="font-size: 42px; font-weight: bold; letter-spacing: 12px; color: #075E54; margin: 24px 0;">{otp_code}</div>
                <p style="color: #888; font-size: 13px;">This code expires in <strong>10 minutes</strong>. Do not share it with anyone.</p>
                <hr style="border: none; border-top: 1px solid #eee; margin: 24px 0;">
                <p style="color: #bbb; font-size: 11px;">Rai Cloud — WhatsApp Business Automation</p>
            </div>
            """

            message = MessageSchema(
                subject=f"Rai Cloud — {subject}",
                recipients=[to_email],
                body=body,
                subtype=MessageType.html,
            )

            fm = FastMail(_get_mail_conf())
            await fm.send_message(message)
            logger.info(f"[EMAIL] Sent successfully to {to_email}")
            return True

        except Exception as e:
            logger.error(f"[EMAIL] Send failed: {e}")
            return False

    @staticmethod
    async def send_team_invite(to_email: str, inviter_name: str, role: str) -> bool:
        logger.info(f"[EMAIL] Team invite to {to_email} from {inviter_name} as {role}")

        if not settings.MAIL_USERNAME:
            return True

        try:
            from fastapi_mail import FastMail, MessageSchema, MessageType

            body = f"""
            <div style="font-family: Arial, sans-serif; max-width: 480px; margin: auto; padding: 32px; border-radius: 12px; border: 1px solid #e0e0e0;">
                <h2 style="color: #075E54;">Rai Cloud — Team Invitation</h2>
                <p style="color: #555; font-size: 15px;"><strong>{inviter_name}</strong> has invited you to join their Rai Cloud team as <strong>{role}</strong>.</p>
                <p style="color: #888; font-size: 13px;">Open the Rai Cloud app and log in with this email to accept the invitation.</p>
                <hr style="border: none; border-top: 1px solid #eee; margin: 24px 0;">
                <p style="color: #bbb; font-size: 11px;">Rai Cloud — WhatsApp Business Automation</p>
            </div>
            """

            message = MessageSchema(
                subject="Rai Cloud — Team Invitation",
                recipients=[to_email],
                body=body,
                subtype=MessageType.html,
            )

            fm = FastMail(_get_mail_conf())
            await fm.send_message(message)
            return True

        except Exception as e:
            logger.error(f"[EMAIL] Team invite failed: {e}")
            return False
