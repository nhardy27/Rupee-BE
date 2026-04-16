# WebSocket functionality is currently disabled in the project
# All WebSocket-related configurations are commented out in:
# - backend/asgi.py
# - backend/settings/base.py
# - requirements.txt

# from channels.generic.websocket import WebsocketConsumer
# import json
# from django.contrib.auth.models import User
# from asgiref.sync import async_to_sync
# from api.User.model import CustomUser
# from channels.db import database_sync_to_async
# from django.utils import timezone
# from datetime import datetime, timedelta
# from api.Budget.model import Budget
# from api.RecurringTransaction.model import RecurringTransaction
# from api.SavingsGoals.model import SavingsGoals
# from api.Notification.model import Notification

# class NotificationConsumer(WebsocketConsumer):
#     def connect(self):
#         self.user = self.scope['user']
#         if self.user.is_anonymous:
#             self.close()
#             return
        
#         self.user_group_name = f'user_{self.user.id}'
        
#         async_to_sync(self.channel_layer.group_add)(
#             self.user_group_name,
#             self.channel_name
#         )
        
#         self.accept()
        
#         # Send pending notifications on connect
#         self.send_pending_notifications()
    
#     def disconnect(self, close_code):
#         if hasattr(self, 'user_group_name'):
#             async_to_sync(self.channel_layer.group_discard)(
#                 self.user_group_name,
#                 self.channel_name
#             )
    
#     def receive(self, text_data):
#         data = json.loads(text_data)
#         if data.get('type') == 'check_notifications':
#             self.check_and_send_notifications()
    
#     def send_pending_notifications(self):
#         notifications = Notification.objects.filter(
#             user=self.user,
#             is_read=False
#         ).order_by('-created_at')[:10]
        
#         for notification in notifications:
#             self.send(text_data=json.dumps({
#                 'type': 'notification',
#                 'id': str(notification.id),
#                 'notification_type': notification.notification_type,
#                 'title': notification.title,
#                 'message': notification.message,
#                 'created_at': notification.created_at.isoformat()
#             }))
    
#     def check_and_send_notifications(self):
#         today = timezone.now().date()
        
#         # Check budgets expiring in 1, 3, 7 days
#         for days in [1, 3, 7]:
#             target_date = today + timedelta(days=days)
            
#             # Budget notifications
#             budgets = Budget.objects.filter(
#                 user=self.user,
#                 quarterly_end_date=target_date
#             )
            
#             for budget in budgets:
#                 title = f"Budget Expiring in {days} day{'s' if days > 1 else ''}"
#                 message = f"Your {budget.type.name} budget expires on {budget.quarterly_end_date}"
#                 self.create_and_send_notification('budget_expiry', title, message)
            
#             # Recurring transaction notifications
#             recurring_txns = RecurringTransaction.objects.filter(
#                 user=self.user,
#                 end_date=target_date,
#                 is_active=True
#             )
            
#             for txn in recurring_txns:
#                 title = f"Recurring Transaction Ending in {days} day{'s' if days > 1 else ''}"
#                 message = f"Your {txn.frequency} {txn.type.name} transaction ends on {txn.end_date}"
#                 self.create_and_send_notification('recurring_transaction_expiry', title, message)
            
#             # Savings goal notifications
#             savings_goals = SavingsGoals.objects.filter(
#                 user=self.user,
#                 deadline=target_date,
#                 status='active'
#             )
            
#             for goal in savings_goals:
#                 title = f"Savings Goal Deadline in {days} day{'s' if days > 1 else ''}"
#                 message = f"Your goal '{goal.goal_name}' deadline is on {goal.deadline}"
#                 self.create_and_send_notification('savings_goal_expiry', title, message)
    
#     def create_and_send_notification(self, notification_type, title, message):
#         # Check if notification already exists
#         existing = Notification.objects.filter(
#             user=self.user,
#             notification_type=notification_type,
#             title=title,
#             created_at__date=timezone.now().date()
#         ).exists()
        
#         if not existing:
#             notification = Notification.objects.create(
#                 user=self.user,
#                 notification_type=notification_type,
#                 title=title,
#                 message=message
#             )
            
#             self.send(text_data=json.dumps({
#                 'type': 'notification',
#                 'id': str(notification.id),
#                 'notification_type': notification.notification_type,
#                 'title': notification.title,
#                 'message': notification.message,
#                 'created_at': notification.created_at.isoformat()
#             }))
    
#     def send_notification(self, event):
#         self.send(text_data=json.dumps({
#             'type': 'notification',
#             'id': event['id'],
#             'notification_type': event['notification_type'],
#             'title': event['title'],
#             'message': event['message'],
#             'created_at': event['created_at']
#         }))