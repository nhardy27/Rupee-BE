# API ENDPOINTS
from django.contrib import admin
from django.urls import path,include
from api.Permission import view as permissionView
from api.Role import view as roleView
from api.User import view as userView
from api.ChangeMyPassword.view import ChangeMyPasswordView
from api.ForgetPassword.view import PasswordResetRequestView, SendForgetPasswordOTP, ResetPasswordWithOTP
from api.IsSuperUser.view import CheckUserType
from api.CreateUser import views as createUserViews

# from api.CustomApi.emailotp import SendEmailOTP,VerifyEmailOTP
from api.Type.view import TypeViewSet
from api.Category.view import CategoryViewSet
from api.PaymentMethod.view import PaymentMethodViewSet
from api.Transactions.view import TransactionViewSet
from api.SmsTransactions.view import SmsTransactionViewSet
from api.Greeting.view import GreetingViewSet
from api.RecurringTransaction.view import RecurringTransactionViewSet
from api.Budget.view import BudgetViewSet
from api.SavingsGoals.view import SavingsGoalsViewSet
from api.AuditLog.view import AuditLogViewSet
from api.aichat.view import AiChatViewSet, AiQuestionViewSet
from api.Notification.view import NotificationViewSet

#Custom API
from api.CustomApi.deleteUser import DeleteUserAPI

from rest_framework import routers
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

router=routers.DefaultRouter()
router.register(r'user',userView.UserViewset, basename='user')
router.register(r'role',roleView.RoleViewset, basename='role')
router.register(r'permission', permissionView.PermissionViewset, basename='permission')
router.register(r'type', TypeViewSet, basename='type')
router.register(r'category', CategoryViewSet, basename='category')
router.register(r'paymentMethod', PaymentMethodViewSet, basename='paymentMethod')
router.register(r'transaction', TransactionViewSet, basename='transaction')
router.register(r'smsTransaction', SmsTransactionViewSet, basename='smsTransaction')
router.register(r'greeting', GreetingViewSet, basename='greeting')
router.register(r'recurring', RecurringTransactionViewSet, basename='recurring')
router.register(r'budgets', BudgetViewSet, basename='budgets')
router.register(r'savingsGoals', SavingsGoalsViewSet, basename='savingsGoals')
router.register(r'auditlog', AuditLogViewSet, basename='auditlog')
router.register(r'aichat', AiChatViewSet, basename='aichat')
router.register(r'aiquestion', AiQuestionViewSet, basename='aiquestion')
router.register(r'notifications', NotificationViewSet, basename='notifications')

# Create a schema view for drf-yasg
schema_view = get_schema_view(
    openapi.Info(
        title="paisaTrack API",
        default_version='v1',
        description="paisaTrack API",
        terms_of_service="https://www.example.com/policies/terms/",
        contact=openapi.Contact(email="contact@example.com"),
        license=openapi.License(name="BSD License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
    authentication_classes=[],
)

urlpatterns = [
    path('',include(router.urls)),
    path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),
    path('changeMyPassword/', ChangeMyPasswordView.as_view(), name='changeMyPassword'),
    path('passwordReset/', PasswordResetRequestView.as_view(), name='passwordResetRequest'),
    # path('pass-reset/<str:temp_token>/', PasswordResetConfirmView.as_view(), name='pass-reset'),  # put it in security(auth) app's urls
    
    # OTP-based Forget Password
    path('passwordReset/send-otp/', SendForgetPasswordOTP.as_view(), name='sendForgetPasswordOTP'),
    path('passwordReset/verify-otp/', ResetPasswordWithOTP.as_view(), name='resetPasswordWithOTP'),
    path('isSuperUser/', CheckUserType.as_view(), name='isSuperUser'),
    path('createUser/', createUserViews.CreateUserAPI.as_view(), name='create-user'),
    
    path('deleteUser/<uuid:user_id>/', DeleteUserAPI.as_view(), name='delete_user'),
    
    # path('sendOtp/', SendEmailOTP.as_view(), name='sendOtp'),
    # path('verifyOtp/', VerifyEmailOTP.as_view(), name='verifyOtp'),
]