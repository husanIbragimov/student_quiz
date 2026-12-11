from src.core.celery import celery_app


@celery_app.task
def generate(generation_id: int) -> None:
    """Makes the quiz."""
