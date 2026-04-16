from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from datetime import timedelta, datetime
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction as db_transaction
from django.db.models import Q
import logging

from .model import SmsTransaction
from .serializer import SmsTransactionSerializer
from api.response_formatter import APIResponse
from api.Type.model import Type

logger = logging.getLogger(__name__)


class SmsTransactionViewSet(viewsets.ModelViewSet):

    serializer_class = SmsTransactionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Return user's SMS transactions with optimized queries"""
        return SmsTransaction.objects.filter(
            user=self.request.user
        ).select_related(
            "transaction", "transaction__type", "transaction__category", "transaction__payment_method"
        ).order_by('-created_at')

    def perform_create(self, serializer):
        """Set user for SMS transaction and check for duplicates"""
        # Check for duplicate before saving
        sms_sender = serializer.validated_data.get('sms_sender', '')
        sms_body = serializer.validated_data.get('sms_body', '')
        received_at = serializer.validated_data.get('received_at', '')
        
        if SmsTransaction.objects.filter(
            user=self.request.user, 
            sms_sender=sms_sender,
            sms_body=sms_body,
            received_at=received_at
        ).exists():
            from rest_framework.exceptions import ValidationError
            raise ValidationError("Duplicate SMS transaction already exists")
            
        serializer.save(user=self.request.user)

    @action(detail=False, methods=['get'])
    def test_create(self, request):
        """Test endpoint to create sample SMS for debugging"""
        sample_sms = {
            'sms_sender': 'HDFCBK',
            'sms_body': 'Rs.1,500.00 debited from A/C **1234 on 10-Apr-26 at AMAZON INDIA UPI:123456789',
            'received_at': timezone.now()
        }
        
        serializer = self.get_serializer(data=sample_sms)
        if serializer.is_valid():
            sms = serializer.save(user=request.user)
            return APIResponse.success("Test SMS created successfully", self.get_serializer(sms).data)
        return APIResponse.error("Failed to create test SMS", serializer.errors)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get SMS processing statistics"""
        queryset = self.get_queryset()
        
        stats = {
            'total_sms': queryset.count(),
            'processed': queryset.filter(is_processed=True).count(),
            'with_transactions': queryset.filter(transaction__isnull=False).count(),
            'rejected': 0,  # Field rejection_reason does not exist in model
            'pending': queryset.filter(is_processed=False).count(),
        }
        
        return APIResponse.success("SMS processing statistics", stats)
    @action(detail=False, methods=['get'])
    def processed(self, request):
        """Get only processed SMS transactions"""
        queryset = self.get_queryset().filter(is_processed=True)
        serializer = self.get_serializer(queryset, many=True)
        return APIResponse.success("Processed SMS transactions", serializer.data)
    
    @action(detail=False, methods=['get'])
    def with_transactions(self, request):
        """Get SMS that successfully created transactions"""
        queryset = self.get_queryset().filter(
            transaction__isnull=False,
            is_processed=True
        )
        
        serializer = self.get_serializer(queryset, many=True)
        return APIResponse.success("SMS with valid transactions", serializer.data)
    
    @action(detail=False, methods=['get'])
    def search(self, request):
        """Search SMS transactions by merchant, reference_id, or amount"""
        query = request.query_params.get('q', '').strip()
        if not query:
            return APIResponse.error("Search query 'q' parameter is required")
        
        queryset = self.get_queryset().filter(
            Q(parsed_merchant__icontains=query) |
            Q(reference_id__icontains=query) |
            Q(sms_body__icontains=query) |
            Q(parsed_amount__icontains=query)
        )
        
        serializer = self.get_serializer(queryset, many=True)
        return APIResponse.success(f"Search results for '{query}'", serializer.data)

    @action(detail=False, methods=['post'])
    def cleanup_fake_transactions(self, request):
        """Remove fake/duplicate transactions and SMS with future dates"""
        current_year = timezone.now().year
        
        # Find SMS with future dates, wrong years, or suspicious amounts
        fake_sms = SmsTransaction.objects.filter(
            user=request.user
        ).filter(
            Q(message_date__year__gt=current_year) |  # Future years
            Q(transaction_date__year__gt=current_year) |  # Future transaction dates
            Q(message_date__year__lt=current_year) |  # Wrong years
            Q(transaction_date__year__lt=current_year) |  # Wrong transaction years
            Q(parsed_amount__gt=50000) |  # Suspicious high amounts
            Q(parsed_amount__lt=1)  # Invalid low amounts
        )
        
        deleted_transactions = 0
        deleted_sms = 0
        
        for sms in fake_sms:
            if sms.transaction:
                # Delete the associated fake transaction
                sms.transaction.delete()
                deleted_transactions += 1
            
            # Delete the SMS
            sms.delete()
            deleted_sms += 1
        
        return APIResponse.success(
            f"Cleanup completed: {deleted_sms} fake SMS and {deleted_transactions} fake transactions removed",
            {
                "deleted_sms": deleted_sms,
                "deleted_transactions": deleted_transactions
            }
        )
    
    @action(detail=False, methods=['post'])
    def fix_wrong_transaction_types(self, request):
        """Fix SMS transactions that have wrong type (debit showing as income)"""
        fixed_count = 0
        
        # Find SMS with debit type but income transaction
        wrong_type_sms = SmsTransaction.objects.filter(
            user=request.user,
            parsed_type='debit',
            transaction__type__name__iexact='income',
            transaction__isnull=False
        )
        
        for sms in wrong_type_sms:
            try:
                # Get or create expense type
                expense_type = Type.objects.filter(name__iexact='expense').first()
                if not expense_type:
                    expense_type = Type.objects.create(name='Expense')
                
                # Update transaction type
                sms.transaction.type = expense_type
                sms.transaction.save()
                fixed_count += 1
                
            except Exception as e:
                logger.error(f"Error fixing transaction type for SMS {sms.id}: {str(e)}")
        
        return APIResponse.success(
            f"Fixed {fixed_count} transactions with wrong types",
            {"fixed_count": fixed_count}
        )

    @action(detail=False, methods=['get'])
    def last_30_days(self, request):
        now = timezone.now()
        current_year = now.year
        thirty_days_ago = now - timedelta(days=30)

        queryset = SmsTransaction.objects.filter(
            user=request.user,
            message_date__gte=thirty_days_ago,
            message_date__lte=now,
            message_date__year=current_year  # Only current year
        ).order_by('-message_date')

        serializer = self.get_serializer(queryset, many=True)
        return APIResponse.success("Last 30 days data (current year only)", serializer.data)

    @action(detail=False, methods=['get'])
    def by_date_range(self, request):
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')

        if not start_date or not end_date:
            return APIResponse.error("start_date and end_date are both required")

        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError:
            return APIResponse.error("Invalid date format. Use YYYY-MM-DD")

        if start > end:
            return APIResponse.error("start_date must be before end_date")

        today = timezone.now().date()
        current_year = today.year
        
        # Restrict to current year only
        if start.year != current_year or end.year != current_year:
            return APIResponse.error(f"Only {current_year} data is allowed")
            
        if start > today:
            return APIResponse.error("start_date cannot be in future")
        if end > today:
            end = today

        queryset = SmsTransaction.objects.filter(
            user=request.user,
            message_date__date__range=[start, end]
        ).order_by('-message_date')

        serializer = self.get_serializer(queryset, many=True)
        return APIResponse.success(f"Data from {start} to {end} (current year only)", serializer.data)

    @action(detail=True, methods=['post'])
    def reprocess(self, request, pk=None):
        """Reprocess SMS transaction"""
        sms = self.get_object()

        sms.is_processed = False
        sms.transaction = None
        sms.save()

        sms.parse_sms()
        transaction_obj = sms.create_transaction()

        if transaction_obj:
            return APIResponse.success("Reprocessed successfully", SmsTransactionSerializer(sms).data)
        return APIResponse.error("Failed to reprocess SMS")

    @action(detail=False, methods=['post'])
    def batch_create(self, request):
        if not isinstance(request.data, list):
            return APIResponse.error("Expected a list of SMS objects")

        if len(request.data) == 0:
            return APIResponse.error("Empty list provided")

        if len(request.data) > 100:
            return APIResponse.error("Maximum 100 items allowed per batch")

        created = []
        errors = []
        duplicates = []

        for i, data in enumerate(request.data):
            try:
                with db_transaction.atomic():
                    # Check for duplicate before creating
                    if self._is_duplicate_sms(data, request.user):
                        duplicates.append({"index": i, "message": "Duplicate SMS already exists"})
                        continue
                        
                    serializer = self.get_serializer(data=data)
                    if serializer.is_valid():
                        serializer.save(user=request.user)
                        created.append(serializer.data)
                    else:
                        errors.append({"index": i, "errors": serializer.errors})
            except Exception as e:
                logger.error(f"batch_create index {i} failed: {str(e)}")
                errors.append({"index": i, "errors": str(e)})

        return Response({
            "success": True,
            "message": f"Processed {len(created)} items successfully, {len(duplicates)} duplicates skipped",
            "created_count": len(created),
            "created": created,
            "duplicate_count": len(duplicates),
            "duplicates": duplicates,
            "error_count": len(errors),
            "errors": errors
        }, status=status.HTTP_207_MULTI_STATUS if errors else status.HTTP_201_CREATED)
    
    def _is_duplicate_sms(self, data, user):
        """Check if SMS is duplicate based on content"""
        sms_sender = data.get('sms_sender', '')
        sms_body = data.get('sms_body', '')
        received_at = data.get('received_at', '')
        
        return SmsTransaction.objects.filter(
            user=user, 
            sms_sender=sms_sender,
            sms_body=sms_body,
            received_at=received_at
        ).exists()