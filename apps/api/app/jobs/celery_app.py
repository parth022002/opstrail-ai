from celery import Celery

from app.core.config import settings

celery_app=Celery("opstrail",broker=settings.CELERY_BROKER_URL,backend=settings.CELERY_RESULT_BACKEND)
celery_app.conf.update(task_serializer="json",result_serializer="json",accept_content=["json"],
    timezone="UTC",enable_utc=True,task_acks_late=True,worker_prefetch_multiplier=1,
    task_track_started=True,task_time_limit=900,task_soft_time_limit=840,
    broker_connection_retry_on_startup=True)
celery_app.autodiscover_tasks(["app.jobs"])
