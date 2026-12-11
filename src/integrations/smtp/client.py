import smtplib
from email.message import EmailMessage

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from src.core.config import settings


class SMTPClient:
    """Sends one HTML email. Blocking, so call it from Celery only (see services/email.py)."""

    templates = Environment(
        loader=FileSystemLoader(settings.ASSETS_DIR / "email_templates"),
        autoescape=True,
        undefined=StrictUndefined,
    )

    def send(self, to: str, subject: str, template: str, context: dict) -> None:
        html = self.templates.get_template(template).render(
            app_name=settings.APP_NAME, subject=subject, **context
        )
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = settings.EMAIL_FROM, to, subject
        message.set_content("Please open this email in an HTML-capable client.")
        message.add_alternative(html, subtype="html")

        smtp_class = smtplib.SMTP_SSL if settings.SMTP_TLS == "ssl" else smtplib.SMTP
        with smtp_class(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            if settings.SMTP_TLS == "starttls":
                smtp.starttls()
            if settings.SMTP_USER:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(message)


smtp_client = SMTPClient()
