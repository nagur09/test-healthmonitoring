"""Celery command entry point: celery -A worker.celery_app:celery worker."""

from app import create_app
from app.celery_ext import celery  # noqa: F401 -- exposed for celery -A worker.celery_app:celery

flask_app = create_app()
