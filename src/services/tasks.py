from src.core.celery import celery_app
from src.integrations.smtp.client import smtp_client


@celery_app.task(
    autoretry_for=(OSError,),  # covers network and SMTP errors
    retry_backoff=True,
    max_retries=5,
)
def send_email(to: str, subject: str, template: str, context: dict) -> None:
    smtp_client.send(to, subject, template, context)
