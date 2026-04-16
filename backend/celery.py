import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings.local')

app = Celery('backend')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Schedule notification check daily at 13:2 PM
app.conf.beat_schedule = {
    'check-expiry-notifications': {
        'task': 'api.Notification.tasks.check_expiry_notifications',
        'schedule': crontab(hour=14, minute=49),
    },
}

app.conf.timezone = 'UTC'