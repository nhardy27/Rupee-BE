from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from api.User.model import CustomUser

# Import notification admin
from api.Notification.admin import NotificationAdmin

admin.site.register(CustomUser, UserAdmin)
