import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )
    
    # Notification Preferences
    enable_notifications = models.BooleanField(default=True)
    enable_budget_notifications = models.BooleanField(default=True)
    enable_savings_notifications = models.BooleanField(default=True)
    enable_recurring_notifications = models.BooleanField(default=True)