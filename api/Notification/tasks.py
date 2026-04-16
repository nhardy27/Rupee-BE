from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from django.db import transaction
from api.Budget.model import Budget
from api.RecurringTransaction.model import RecurringTransaction
from api.SavingsGoals.model import SavingsGoals
from .model import Notification
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def check_expiry_notifications(self):
    """Check for expiring items and create notifications 7, 3, and 1 days before expiry"""
    try:
        today = timezone.now().date()
        notification_days = [1, 3, 7]
        total_created = 0
        
        logger.info(f"Starting notification check for {today}")
        
        for days in notification_days:
            target_date = today + timedelta(days=days)
            logger.info(f"Checking items expiring on {target_date} ({days} days from now)")
            
            # Check budgets
            budget_count = _create_budget_notifications(target_date, days)
            
            # Check recurring transactions
            recurring_count = _create_recurring_notifications(target_date, days)
            
            # Check savings goals
            savings_count = _create_savings_notifications(target_date, days)
            
            day_total = budget_count + recurring_count + savings_count
            total_created += day_total
            
            logger.info(f"Created {day_total} notifications for {days} days before expiry")
        
        logger.info(f"Notification check completed. Total notifications created: {total_created}")
        return {
            'status': 'success',
            'total_notifications_created': total_created,
            'checked_date': today.isoformat()
        }
        
    except Exception as exc:
        logger.error(f"Error in check_expiry_notifications: {str(exc)}")
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying task (attempt {self.request.retries + 1}/{self.max_retries})")
            raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))
        else:
            logger.error("Max retries reached, task failed")
            return {
                'status': 'error',
                'error': str(exc),
                'total_notifications_created': 0
            }


def _create_budget_notifications(target_date, days):
    """Create notifications for expiring budgets"""
    count = 0
    
    try:
        budgets = Budget.objects.filter(
            quarterly_end_date=target_date,
            deleted_at__isnull=True,
            user__enable_notifications=True,  # Only users who want notifications
            user__enable_budget_notifications=True  # Only users who want budget notifications
        ).select_related('user', 'type')
        
        logger.info(f"Found {budgets.count()} budgets expiring on {target_date}")
        
        for budget in budgets:
            try:
                # Check for existing notification to prevent duplicates
                existing = Notification.objects.filter(
                    user=budget.user,
                    notification_type='budget_expiry',
                    message__contains=budget.type.name,
                    created_at__date=timezone.now().date()
                ).exists()
                
                if not existing:
                    with transaction.atomic():
                        Notification.objects.create(
                            user=budget.user,
                            notification_type='budget_expiry',
                            title=f"Budget expires in {days} day{'s' if days > 1 else ''}",
                            message=f"Your {budget.type.name} budget expires on {budget.quarterly_end_date}. Amount: ₹{budget.amount}",
                            priority='high' if days == 1 else 'medium'
                        )
                        count += 1
                        logger.info(f"Created budget notification for user {budget.user.username}")
                else:
                    logger.info(f"Budget notification already exists for user {budget.user.username}")
                        
            except Exception as e:
                logger.error(f"Error creating budget notification for {budget.id}: {str(e)}")
    
    except Exception as e:
        logger.error(f"Error in _create_budget_notifications: {str(e)}")
    
    return count


def _create_recurring_notifications(target_date, days):
    """Create notifications for expiring recurring transactions"""
    count = 0
    
    try:
        transactions = RecurringTransaction.objects.filter(
            end_date=target_date,
            is_active=True,
            deleted_at__isnull=True,
            user__enable_notifications=True,  # Only users who want notifications
            user__enable_recurring_notifications=True  # Only users who want recurring notifications
        ).select_related('user', 'type', 'category')
        
        logger.info(f"Found {transactions.count()} recurring transactions expiring on {target_date}")
        
        for txn in transactions:
            try:
                # Check for existing notification
                existing = Notification.objects.filter(
                    user=txn.user,
                    notification_type='recurring_transaction_expiry',
                    message__contains=txn.category.name,
                    created_at__date=timezone.now().date()
                ).exists()
                
                if not existing:
                    with transaction.atomic():
                        Notification.objects.create(
                            user=txn.user,
                            notification_type='recurring_transaction_expiry',
                            title=f"Recurring transaction ends in {days} day{'s' if days > 1 else ''}",
                            message=f"Your {txn.frequency} {txn.type.name} transaction - {txn.category.name} ends on {txn.end_date}. Amount: ₹{txn.amount}",
                            priority='high' if days == 1 else 'medium'
                        )
                        count += 1
                        logger.info(f"Created recurring transaction notification for user {txn.user.username}")
                else:
                    logger.info(f"Recurring transaction notification already exists for user {txn.user.username}")
                    
            except Exception as e:
                logger.error(f"Error creating recurring transaction notification for {txn.id}: {str(e)}")
    
    except Exception as e:
        logger.error(f"Error in _create_recurring_notifications: {str(e)}")
    
    return count


def _create_savings_notifications(target_date, days):
    """Create notifications for expiring savings goals"""
    count = 0
    
    try:
        goals = SavingsGoals.objects.filter(
            deadline=target_date,
            status='active',
            deleted_at__isnull=True,
            user__enable_notifications=True,  # Only users who want notifications
            user__enable_savings_notifications=True  # Only users who want savings notifications
        ).select_related('user')
        
        logger.info(f"Found {goals.count()} savings goals expiring on {target_date}")
        
        for goal in goals:
            try:
                # Check for existing notification
                existing = Notification.objects.filter(
                    user=goal.user,
                    notification_type='savings_goal_expiry',
                    message__contains=goal.goal_name,
                    created_at__date=timezone.now().date()
                ).exists()
                
                if not existing:
                    with transaction.atomic():
                        progress = goal.progress_percentage
                        Notification.objects.create(
                            user=goal.user,
                            notification_type='savings_goal_expiry',
                            title=f"Savings goal deadline in {days} day{'s' if days > 1 else ''}",
                            message=f"Your goal '{goal.goal_name}' deadline is on {goal.deadline}. Progress: {progress:.1f}% (₹{goal.saved_amount:.2f} of ₹{goal.target_amount})",
                            priority='high' if days == 1 else 'medium'
                        )
                        count += 1
                        logger.info(f"Created savings goal notification for user {goal.user.username}")
                else:
                    logger.info(f"Savings goal notification already exists for user {goal.user.username}")
                    
            except Exception as e:
                logger.error(f"Error creating savings goal notification for {goal.id}: {str(e)}")
    
    except Exception as e:
        logger.error(f"Error in _create_savings_notifications: {str(e)}")
    
    return count


@shared_task
def create_custom_notification(user_id, notification_type, title, message):
    """Create a custom notification for a specific user"""
    try:
        from api.User.model import CustomUser
        user = CustomUser.objects.get(id=user_id)
        
        notification = Notification.objects.create(
            user=user,
            notification_type=notification_type,
            title=title,
            message=message,
            priority='medium'  # Default priority for custom notifications
        )
        
        logger.info(f"Created custom notification {notification.id} for user {user.username}")
        return {
            'status': 'success',
            'notification_id': str(notification.id)
        }
        
    except Exception as e:
        logger.error(f"Error creating custom notification: {str(e)}")
        return {
            'status': 'error',
            'message': str(e)
        }