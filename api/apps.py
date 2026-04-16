from django.apps import AppConfig


class ApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'api'

    def ready(self):
        import api.User.model
        import api.UserProfile
        import api.Type.model
        import api.Category.model
        import api.PaymentMethod.model
        import api.Transactions.model
        import api.SmsTransactions.model
        import api.Greeting.model
        import api.RecurringTransaction.model
        import api.Budget.model
        import api.SavingsGoals.model
        import api.AuditLog.model
        import api.aichat.model
        import api.Notification.model