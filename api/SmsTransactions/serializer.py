from rest_framework import serializers
from django.utils import timezone
from .model import SmsTransaction
from api.Transactions.serializer import TransactionSerializer
import logging

logger = logging.getLogger(__name__)


class SmsTransactionSerializer(serializers.ModelSerializer):

    transaction_details = TransactionSerializer(source="transaction", read_only=True)

    class Meta:
        model = SmsTransaction
        fields = "__all__"
        read_only_fields = [
            "id",
            "user",
            "transaction",
            "message_date",
            "parsed_amount",
            "parsed_type",
            "parsed_merchant",
            "transaction_date",
            "is_processed",
            "created_at",
            "updated_at",
        ]

    def validate_received_at(self, value):
        """Validate received_at is not in future and not too old"""
        if not value:
            raise serializers.ValidationError("received_at is required")
            
        now = timezone.now()
        current_year = now.year
        ninety_days_ago = now - timezone.timedelta(days=90)

        if value > now:
            raise serializers.ValidationError("SMS cannot be from the future")
        
        # Allow current and previous year data
        if value.year not in [current_year, current_year - 1]:
            raise serializers.ValidationError(f"Only {current_year} and {current_year - 1} data is allowed")
            
        if value < ninety_days_ago:
            raise serializers.ValidationError("SMS older than 90 days is not allowed")
            
        return value

    def validate_sms_body(self, value):
        """SMS body empty nahi honi chahiye aur sirf bank/transaction related hi allowed hai"""
        import re
        if not value or not value.strip():
            raise serializers.ValidationError("sms_body cannot be empty")
            
        body = value.strip()
        body_lower = body.lower()
        
        # Basic check for financial keywords
        financial_keywords = [
            'debited', 'credited', 'rs.', ' rs ', 'inr', '₹', 
            'a/c', 'acct', 'account', 'balance', 'txn', 'transaction',
            'spent', 'payment', 'upi', 'sent', 'received'
        ]
        
        has_keyword = any(keyword in body_lower for keyword in financial_keywords)
        amount_pattern = re.search(r'(rs\.?|inr|₹)\s*\d+', body_lower)
        
        if not (has_keyword or amount_pattern):
            raise serializers.ValidationError("Only bank/transaction related SMS are allowed")
            
        return body

    def validate_sms_sender(self, value):
        """Validate sender is not empty and seems like a commercial sender"""
        import re
        if not value or not value.strip():
            raise serializers.ValidationError("sms_sender cannot be empty")
            
        sender = value.strip().upper()
        
        # Check if sender is a personal mobile number (digits only, possibly starting with +)
        # Commercial SMS typically have alphanumeric sender IDs (e.g., AD-HDFCBK, AX-ICICIB)
        if re.match(r'^[\+\d\s\-\(\)]{10,15}$', sender.replace(' ', '')):
            raise serializers.ValidationError("Personal SMS senders are not allowed")
            
        return sender

    def validate(self, attrs):
        """Cross-field validation"""
        if 'received_at' not in attrs or attrs.get('received_at') is None:
            raise serializers.ValidationError({"received_at": "This field is required"})
        return attrs

    def create(self, validated_data):
        """Create SMS transaction and auto-process it"""
        # Ensure user is set from context
        validated_data['user'] = self.context['request'].user
        
        sms_transaction = SmsTransaction.objects.create(**validated_data)

        try:
            sms_transaction.parse_sms()
            sms_transaction.create_transaction()
        except Exception as e:
            logger.warning(f"SMS processing failed for {sms_transaction.id}: {str(e)}")

        return sms_transaction