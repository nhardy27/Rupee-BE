import uuid
from django.db import models
from api.Transactions.model import Transaction
from api.User.model import CustomUser
from api.Type.model import Type
from api.Category.model import Category
from api.PaymentMethod.model import PaymentMethod
from decimal import Decimal, InvalidOperation
import re
from datetime import datetime, timedelta
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)


class SmsTransaction(models.Model):
    """Model to store and process SMS transactions from banks"""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="user_sms_transaction_FK", db_index=True)
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name="sms_transaction_FK", db_index=True, null=True, blank=True)

    sms_sender = models.CharField(max_length=255, db_index=True)
    sms_body = models.TextField()
    reference_id = models.CharField(max_length=255, blank=True, null=True, db_index=True)

    received_at = models.DateTimeField(db_index=True)
    message_date = models.DateTimeField(db_index=True, null=True, blank=True)
    transaction_date = models.DateTimeField(null=True, blank=True, db_index=True)

    parsed_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    parsed_type = models.CharField(max_length=50, null=True, blank=True)
    parsed_merchant = models.CharField(max_length=255, null=True, blank=True)
    is_processed = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.sms_sender} - {self.reference_id}"

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'reference_id']),
            models.Index(fields=['user', 'received_at']),
            models.Index(fields=['user', 'is_processed']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'sms_sender', 'sms_body', 'received_at'],
                name='unique_sms_content'
            )
        ]

    def save(self, *args, **kwargs):
        now = timezone.now()

        # Fix future received_at
        if self.received_at and self.received_at > now:
            logger.warning(f"SMS {self.id}: received_at was in future ({self.received_at}), capped to now")
            self.received_at = now

        # Set message_date from received_at if not set
        if self.received_at and not self.message_date:
            self.message_date = self.received_at

        # Fix future message_date
        if self.message_date and self.message_date > now:
            self.message_date = now

        super().save(*args, **kwargs)

    def _safe_parse_date(self, date_str, time_str):
        """
        Convert naive datetime string to timezone-aware datetime.
        Returns None for future dates or dates older than current year.
        """
        now = timezone.now()
        current_year = now.year
        
        for date_format in ['%d-%m-%Y', '%d/%m/%Y', '%d-%m-%y', '%d/%m/%y']:
            try:
                naive_dt = datetime.strptime(f"{date_str} {time_str}", f"{date_format} %H:%M")
                
                # Fix 2-digit year interpretation - be more strict
                if date_format.endswith('-y') or date_format.endswith('/y'):
                    # For 2-digit years, assume current century if reasonable
                    if naive_dt.year < 2000:
                        naive_dt = naive_dt.replace(year=naive_dt.year + 100)
                    
                    # If still unreasonable, try previous century
                    if naive_dt.year > current_year + 1:
                        naive_dt = naive_dt.replace(year=naive_dt.year - 100)
                
                # Allow current and previous year
                if naive_dt.year not in [current_year, current_year - 1]:
                    logger.warning(f"SMS parse: year {naive_dt.year} not in allowed range, rejected")
                    return None
                
                # Check if datetime is in future (with 1 hour tolerance for timezone issues)
                current_naive = now.replace(tzinfo=None)
                tolerance = timedelta(hours=1)
                if naive_dt > (current_naive + tolerance):
                    logger.warning(f"SMS parse: datetime was in future ({naive_dt}), rejected")
                    return None
                
                # Convert to timezone-aware
                aware_dt = timezone.make_aware(naive_dt, timezone.get_current_timezone())
                
                # Final check after timezone conversion
                if aware_dt > (now + tolerance):
                    logger.warning(f"SMS parse: aware datetime was in future ({aware_dt}), rejected")
                    return None
                    
                return aware_dt
            except (ValueError, OSError):
                continue
        return None

    def parse_sms(self):
        """Parse SMS body to extract transaction details using regex patterns"""
        sms = self.sms_body.upper()

        # Extract amount
        amount_patterns = [
            r'RS\.?\s*(\d+(?:,\d+)*(?:\.\d{1,2})?)',
            r'INR\s*(\d+(?:,\d+)*(?:\.\d{1,2})?)',
            r'₹\s*(\d+(?:,\d+)*(?:\.\d{1,2})?)',
            r'(\d+(?:,\d+)*(?:\.\d{1,2})?)\s*(?:CREDITED|DEBITED|SPENT|SENT)',
        ]
        for pattern in amount_patterns:
            match = re.search(pattern, sms)
            if match:
                try:
                    amount_str = match.group(1).replace(',', '')
                    parsed_amount = Decimal(amount_str)
                    if parsed_amount > 0:
                        self.parsed_amount = parsed_amount
                        break
                except (InvalidOperation, ValueError):
                    continue

        # Transaction type
        if any(w in sms for w in ['DEBITED', 'DEBIT', 'SPENT', 'SENT']):
            self.parsed_type = 'debit'
        elif any(w in sms for w in ['CREDITED', 'CREDIT', 'RECEIVED']):
            self.parsed_type = 'credit'

        # Extract merchant
        merchant_patterns = [
            r'AT\s+([A-Z0-9\s\-\.]+?)\s+(?:ON|AVL|REF|UPI|V[A-Z]|INFO|\.)',
            r'TO\s+([A-Z0-9\s\-\.]+?)\s+(?:ON|AVL|REF|UPI|V[A-Z]|INFO|\.)',
            r'FROM\s+([A-Z0-9\s\-\.]+?)\s+(?:ON|AVL|REF|UPI|V[A-Z]|INFO|\.)',
            r'(?:DEBITED|CREDITED|SPENT|SENT).*?(?:AT|TO|FROM|ON)\s+([A-Z0-9\s\-\.]+?)\s+(?:ON|AVL|REF|UPI|V[A-Z]|INFO|\.)',
        ]
        for pattern in merchant_patterns:
            match = re.search(pattern, sms)
            if match:
                merchant = match.group(1).strip()
                if 'UPI' in merchant:
                    merchant = merchant.replace('UPI', '').strip()
                if merchant.endswith('.'):
                    merchant = merchant[:-1].strip()
                self.parsed_merchant = merchant
                break

        # Extract reference ID
        ref_patterns = [
            r'REF(?:ERENCE)?\s*(?:NO\.?)?\s*:?\s*([A-Z0-9]{5,})',
            r'TXN(?:ID)?\s*:?\s*([A-Z0-9]{5,})',
            r'UPI\s+(?:REF(?:ERENCE)?|ID)\s*:?\s*([A-Z0-9]{5,})',
            r'UTR\s*:?\s*([A-Z0-9]{5,})',
            r'UPI[:\s]+([A-Z0-9]{5,})',
        ]
        for pattern in ref_patterns:
            match = re.search(pattern, sms)
            if match:
                self.reference_id = match.group(1)
                break

        # Extract transaction date from SMS
        date_patterns = [
            r'ON\s+(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\s+AT\s+(\d{1,2}:\d{2})',
            r'(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\s+(\d{1,2}:\d{2})',
        ]
        for pattern in date_patterns:
            match = re.search(pattern, sms)
            if match:
                date_str = match.group(1)
                time_str = match.group(2) if len(match.groups()) > 1 else '00:00'
                parsed_dt = self._safe_parse_date(date_str, time_str)
                if parsed_dt:
                    self.transaction_date = parsed_dt
                    break

        # Fallback: use received_at (which is already capped)
        if not self.transaction_date and self.received_at:
            self.transaction_date = self.received_at

        self.save()

    def create_transaction(self):
        """Create Transaction record from parsed SMS data with strict validation"""
        if self.is_processed or not self.parsed_amount or self.parsed_amount <= 0:
            return None

        # Duplicate check
        if self.transaction:
            return self.transaction

        # CRITICAL: Validate transaction date is not in future
        transaction_date = self.transaction_date or self.received_at
        current_year = timezone.now().year
        
        if transaction_date and transaction_date.date().year not in [current_year, current_year - 1]:
            logger.error(f"SMS {self.id}: Transaction year {transaction_date.date().year} not in allowed range, skipping")
            return None
            
        if transaction_date and transaction_date.date() > timezone.now().date():
            logger.error(f"SMS {self.id}: Transaction date is in future ({transaction_date.date()}), skipping")
            return None

        # CRITICAL: Validate amount is reasonable (₹0.01 to ₹100,000)
        if self.parsed_amount < 0.01 or self.parsed_amount > 100000:
            logger.warning(f"SMS {self.id}: Suspicious amount ₹{self.parsed_amount}, skipping transaction creation")
            return None

        # Additional duplicate check by reference_id and amount
        if self.reference_id:
            existing_sms = SmsTransaction.objects.filter(
                user=self.user,
                reference_id=self.reference_id,
                parsed_amount=self.parsed_amount,
                is_processed=True
            ).exclude(id=self.id).first()
            
            if existing_sms and existing_sms.transaction:
                logger.warning(f"Duplicate SMS detected: {self.reference_id}, linking to existing transaction")
                self.transaction = existing_sms.transaction
                self.is_processed = True
                self.save()
                return self.transaction

        try:
            # FIXED: Correct transaction type mapping
            if self.parsed_type == 'credit':
                transaction_type = Type.objects.filter(name__iexact='income').first()
                if not transaction_type:
                    transaction_type = Type.objects.create(name='Income')
            else:  # debit should create expense
                transaction_type = Type.objects.filter(name__iexact='expense').first()
                if not transaction_type:
                    transaction_type = Type.objects.create(name='Expense')

            # Get or create category
            category = Category.objects.filter(name='SMS Transaction', type=transaction_type).first()
            if not category:
                category = Category.objects.create(name='SMS Transaction', type=transaction_type)

            # Get or create payment method
            payment_method = PaymentMethod.objects.filter(payment_method='Bank SMS').first()
            if not payment_method:
                payment_method = PaymentMethod.objects.create(payment_method='Bank SMS')

            # Create transaction with proper description
            description = f"SMS: {self.parsed_merchant or 'Unknown'}" if self.parsed_merchant else f"SMS Transaction - {self.reference_id or 'No Ref'}"
            
            transaction = Transaction.objects.create(
                user=self.user,
                type=transaction_type,
                category=category,
                payment_method=payment_method,
                amount=self.parsed_amount,
                transaction_date=transaction_date.date(),
                description=description[:200]  # Limit description length
            )

            self.transaction = transaction
            self.is_processed = True
            self.save()

            logger.info(f"Transaction created: {transaction.id} for SMS {self.id} - Type: {transaction_type.name}")
            return transaction

        except Exception as e:
            logger.error(f"Error creating transaction for SMS {self.id}: {str(e)}")
            return None