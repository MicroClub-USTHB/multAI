import asyncio
import json
import urllib.error
import urllib.request

from app.core.config import settings
from app.core.logger import logger


RESEND_EMAILS_URL = "https://api.resend.com/emails"


class EmailSender:
    @staticmethod
    def _error_code(body: bytes) -> str:
        """The provider's error code only: the body can echo the recipient.
        bortocall names it "code", Resend "name"."""
        try:
            error = json.loads(body)
            code = error.get("code") or error.get("name")
        except (ValueError, AttributeError):
            return "unknown"
        return code if isinstance(code, str) else "unknown"

    @staticmethod
    def _request(message: dict[str, object]) -> tuple[str, dict[str, object]]:
        """URL and JSON body of the message for the configured provider."""
        if settings.EMAIL_PROVIDER == "resend":
            return RESEND_EMAILS_URL, message
        url = f"{settings.EMAIL_HTTP_BASE_URL.rstrip('/')}/messages"
        return url, {**message, "category": "transactional"}

    @staticmethod
    def _accepted(result: dict[str, object]) -> str | None:
        """The message id when the provider took the message, else None.
        Resend answers {"id"}; bortocall {"message_id", "accepted"}, with
        accepted empty for an address it suppressed earlier."""
        if settings.EMAIL_PROVIDER == "resend":
            message_id = result.get("id")
        elif result.get("accepted"):
            message_id = result.get("message_id")
        else:
            return None
        return str(message_id) if message_id else None

    @staticmethod
    async def send_otp_email(to_email: str, otp: str, purpose: str = "register") -> bool:
        if not settings.EMAIL_HTTP_API_KEY:
            if settings.environment == "dev":
                logger.warning(
                    "EMAIL_HTTP_API_KEY is not set. Skipping email sending."
                )
                # In development without a key, just log the OTP
                logger.info("MOCK EMAIL to %s: Your OTP is %s", to_email, otp)
                return True
            logger.error("EMAIL_HTTP_API_KEY is not set: cannot send the OTP email")
            return False
        if not settings.EMAIL_FROM:
            logger.error("EMAIL_FROM is not set: cannot send the OTP email")
            return False

        headers = {
            "Authorization": f"Bearer {settings.EMAIL_HTTP_API_KEY}",
            "Content-Type": "application/json",
            # Not urllib's default: an API behind a CDN may refuse it.
            "User-Agent": "multAI-Backend/1.0",
        }

        html_content = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
            <h2>{"Réinitialisation de votre mot de passe multAI" if purpose == "password_reset" else "Bienvenue sur multAI !"}</h2>
            <p>{"Voici votre code pour choisir un nouveau mot de passe :" if purpose == "password_reset" else "Voici votre code de vérification :"}</p>
            <h1 style="background: #f4f4f4; padding: 10px; letter-spacing: 5px; text-align: center;">{otp}</h1>
            <p>Ce code est valide pendant 10 minutes.</p>
            {"<p>Si vous n'avez rien demandé, ignorez cet e-mail : votre mot de passe ne change pas.</p>" if purpose == "password_reset" else ""}
        </div>
        """

        url, data = EmailSender._request(
            {
                "from": settings.EMAIL_FROM,
                "to": [to_email],
                "subject": (
                    "Réinitialiser votre mot de passe multAI"
                    if purpose == "password_reset"
                    else "Votre code de vérification multAI"
                ),
                "html": html_content,
            }
        )

        req = urllib.request.Request(
            url, data=json.dumps(data).encode("utf-8"), headers=headers, method="POST"
        )

        def _send() -> bool:
            try:
                with urllib.request.urlopen(req, timeout=10) as response:
                    result = json.loads(response.read() or b"{}")
                message_id = EmailSender._accepted(result)
                if message_id is None:
                    logger.error(
                        "Email API (%s) did not take the message",
                        settings.EMAIL_PROVIDER,
                    )
                    return False
                logger.info("Email accepted by the email API: %s", message_id)
                return True
            except urllib.error.HTTPError as e:
                logger.error(
                    "Email API (%s) refused the message: HTTP %s (%s)",
                    settings.EMAIL_PROVIDER,
                    e.code,
                    EmailSender._error_code(e.read()),
                )
                return False
            except Exception as e:
                logger.error("Error sending email: %s", type(e).__name__)
                return False

        return await asyncio.to_thread(_send)
