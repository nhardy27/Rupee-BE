# This will make sure the app is always imported when
# Django starts so that shared_task will use this app.
# Only import celery if it's available (for development without celery)
try:
    from .celery import app as celery_app
    __all__ = ('celery_app',)
except ImportError:
    # Celery not installed, skip celery setup
    pass