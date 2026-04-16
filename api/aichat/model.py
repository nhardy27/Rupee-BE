from django.db import models
from django.core.cache import cache
from django.core.validators import MinLengthValidator
from django.core.exceptions import ValidationError
from ..User.model import CustomUser
import uuid


class AiQuestion(models.Model):
    CATEGORY_CHOICES = [
        ('FINANCIAL', 'Financial'),
        ('BUDGETING', 'Budgeting'),
        ('INSIGHTS', 'Insights'),
        ('SPENDING', 'Spending'),
        ('ANALYSIS', 'Analysis'),
        ('TRENDS', 'Trends'),
        ('BUDGET', 'Budget'),
        ('PATTERNS', 'Patterns'),
        ('TIPS', 'Tips'),
    ]

    LOGIC_TYPE_CHOICES = [
        ('spending_summary', 'Spending Summary'),
        ('category_analysis', 'Category Analysis'),
        ('trend_analysis', 'Trend Analysis'),
        ('budget_analysis', 'Budget Analysis'),
        ('weekly_summary', 'Weekly Summary'),
        ('monthly_summary', 'Monthly Summary'),
        ('daily_average', 'Daily Average'),
        ('top_transactions', 'Top Transactions'),
        ('savings_analysis', 'Savings Analysis'),
        ('expense_tips', 'Expense Tips'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    question = models.TextField(
        db_index=True,
        validators=[MinLengthValidator(10, "Question must be at least 10 characters")]
    )
    category = models.CharField(
        max_length=20, 
        choices=CATEGORY_CHOICES, 
        default='FINANCIAL', 
        db_index=True
    )
    
    response_template = models.TextField(
        validators=[MinLengthValidator(10, "Response template must be at least 10 characters")],
        help_text="Use {total}, {category_data}, {top_category}, {top_amount}, {advice}, {period}, {percentage}"
    )
    
    logic_type = models.CharField(
        max_length=50, 
        choices=LOGIC_TYPE_CHOICES, 
        null=True, 
        blank=True,
        help_text="Logic type for dynamic questions"
    )

    is_active = models.BooleanField(default=True, db_index=True)
    is_dynamic = models.BooleanField(default=True, help_text="Requires user data processing")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_active', 'category']),
            models.Index(fields=['logic_type']),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(is_dynamic=False) | models.Q(logic_type__isnull=False),
                name='dynamic_requires_logic_type'
            )
        ]

    def __str__(self):
        return f"{self.category} - {self.question[:50]}"

    def clean(self):
        """Validate model data"""
        if self.is_dynamic and not self.logic_type:
            raise ValidationError("Dynamic questions must have a logic_type")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        cache.delete('active_ai_questions')

    @classmethod
    def get_active_questions(cls, category=None):
        cache_key = f'active_ai_questions_{category or "all"}'
        questions = cache.get(cache_key)
        if questions is None:
            queryset = cls.objects.filter(is_active=True)
            if category:
                queryset = queryset.filter(category=category)
            questions = list(queryset)
            cache.set(cache_key, questions, 300)
        return questions


class AiChat(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='ai_chats',
        db_index=True
    )

    question = models.ForeignKey(
        AiQuestion,
        on_delete=models.CASCADE,
        related_name='user_chats'
    )

    generated_response = models.TextField(blank=True, null=True)
    user_data = models.JSONField(blank=True, null=True)
    processing_time = models.FloatField(
        null=True, 
        blank=True, 
        help_text="Response generation time in seconds"
    )
    
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING',
        db_index=True
    )
    
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['question', '-created_at']),
            models.Index(fields=['status', '-created_at']),
        ]
        constraints = []

    def __str__(self):
        return f"{self.user.username} - {self.question.question[:30]}"
