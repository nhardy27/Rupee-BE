from rest_framework import viewsets, filters, status, exceptions as rest_framework_exceptions
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Sum, Count
from django.db import transaction
import django.http
from django.core.cache import cache
from django.utils import timezone
from datetime import timedelta
import time
import logging

from ..Transactions.model import Transaction
from ..Budget.model import Budget
from ..SavingsGoals.model import SavingsGoals
from ..Type.model import Type
from .model import AiQuestion, AiChat
from .serializer import (
    AiQuestionSerializer, AiQuestionListSerializer, 
    AiChatSerializer, AiChatCreateSerializer
)

logger = logging.getLogger(__name__)


class AiQuestionViewSet(viewsets.ModelViewSet):
    serializer_class = AiQuestionSerializer
    queryset = AiQuestion.objects.annotate(usage_count=Count('user_chats'))
    permission_classes = [IsAdminUser]

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'is_active', 'is_dynamic']
    search_fields = ['question', 'response_template', 'category']
    ordering_fields = ['created_at', 'usage_count']
    ordering = ['-created_at']

    def perform_create(self, serializer):
        serializer.save()
        cache.delete('active_ai_questions')

    def perform_update(self, serializer):
        serializer.save()
        cache.delete('active_ai_questions')

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        """Delete question with related chats"""
        try:
            instance = self.get_object()
            chat_count = instance.user_chats.count()
            
            if chat_count > 0:
                logger.info(f"Deleting AiQuestion {instance.id} with {chat_count} related chats")
            
            instance.delete()
            cache.delete('active_ai_questions')
            
            return Response(status=status.HTTP_204_NO_CONTENT)
            
        except django.http.Http404:
            raise
        except Exception as e:
            logger.error(f"Error deleting AiQuestion: {str(e)}")
            return Response(
                {'error': 'Failed to delete question'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['post'])
    def bulk_activate(self, request):
        """Bulk activate/deactivate questions"""
        ids = request.data.get('ids', [])
        is_active = request.data.get('is_active', True)
        
        if not ids:
            return Response({'error': 'No IDs provided'}, status=400)
        
        updated = AiQuestion.objects.filter(id__in=ids).update(is_active=is_active)
        cache.delete('active_ai_questions')
        
        return Response({'updated': updated})

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def form_data(self, request):
        """Get form data for creating questions"""
        return Response({
            'categories': [
                {'value': choice[0], 'label': choice[1]} 
                for choice in AiQuestion.CATEGORY_CHOICES
            ],
            'logic_types': [
                {'value': choice[0], 'label': choice[1]} 
                for choice in AiQuestion.LOGIC_TYPE_CHOICES
            ],
            'placeholders': {
                'available': [
                    '{total}', '{category_data}', '{top_category}', 
                    '{top_amount}', '{advice}', '{period_days}', 
                    '{percentage_change}', '{trend}', '{daily_avg}',
                    '{transaction_count}', '{weekend_spending}',
                    '{weekday_spending}', '{weekend_percentage}',
                    '{current_total}', '{previous_total}',
                    '{estimated_budget}', '{budget_usage}', '{remaining_budget}'
                ],
                'description': 'Use placeholders like {total}, {category_data}, {top_category}, etc. in your response template'
            }
        })

    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated])
    def create_question(self, request):
        """Create a new AI question - User-friendly endpoint"""
        try:
            data = request.data
            
            # Extract and validate required fields
            question = data.get('question', '').strip()
            category = data.get('category', '').upper()
            logic_type = data.get('logic_type', '').lower() if data.get('logic_type') else None
            response_template = data.get('response_template', '').strip()
            is_active = data.get('is_active', True)
            is_dynamic = data.get('is_dynamic', True)
            
            # Validation
            if not question:
                return Response({'error': 'Question is required'}, status=400)
            
            if len(question) < 10:
                return Response({'error': 'Question must be at least 10 characters'}, status=400)
            
            if not category:
                return Response({'error': 'Category is required'}, status=400)
            
            # Validate category
            valid_categories = [choice[0] for choice in AiQuestion.CATEGORY_CHOICES]
            if category not in valid_categories:
                return Response({
                    'error': f'Invalid category. Valid options: {valid_categories}'
                }, status=400)
            
            if not response_template:
                return Response({'error': 'Response template is required'}, status=400)
            
            if len(response_template) < 10:
                return Response({'error': 'Response template must be at least 10 characters'}, status=400)
            
            # Validate logic type for dynamic questions
            if is_dynamic:
                if not logic_type:
                    return Response({'error': 'Logic type is required for dynamic questions'}, status=400)
                
                valid_logic_types = [choice[0] for choice in AiQuestion.LOGIC_TYPE_CHOICES]
                if logic_type not in valid_logic_types:
                    return Response({
                        'error': f'Invalid logic type. Valid options: {valid_logic_types}'
                    }, status=400)
            
            # Check if question already exists
            if AiQuestion.objects.filter(question__iexact=question).exists():
                return Response({'error': 'Question already exists'}, status=400)
            
            # Create the question
            ai_question = AiQuestion.objects.create(
                question=question,
                category=category,
                logic_type=logic_type if is_dynamic else None,
                response_template=response_template,
                is_active=is_active,
                is_dynamic=is_dynamic
            )
            
            # Clear cache
            cache.delete('active_ai_questions')
            
            # Return created question
            serializer = AiQuestionSerializer(ai_question)
            return Response({
                'message': 'AI question created successfully',
                'question': serializer.data
            }, status=201)
            
        except Exception as e:
            logger.error(f"Error creating AI question: {str(e)}")
            return Response({
                'error': f'Failed to create question: {str(e)}'
            }, status=500)


class AiChatViewSet(viewsets.ModelViewSet):
    serializer_class = AiChatSerializer
    permission_classes = [IsAuthenticated]

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['question__category']
    search_fields = ['question__question', 'generated_response']
    ordering_fields = ['created_at']
    ordering = ['-created_at']

    def get_queryset(self):
        """Optimized queryset with proper relations"""
        queryset = AiChat.objects.select_related('user', 'question')
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(user=self.request.user)

    def _invalidate_user_cache(self, user_id):
        """Invalidate all user cache patterns"""
        patterns = ['spending_summary', 'category_analysis', 'trend_analysis', 'budget_analysis', 'weekly_summary']
        for pattern in patterns:
            for days in [7, 30]:
                cache.delete(f'{pattern}_{user_id}_{days}')

    @action(detail=False, methods=['get'], url_path='categories')
    def get_categories(self, request):
        """Get all available categories with their display names"""
        categories = [
            {'value': choice[0], 'label': choice[1]} 
            for choice in AiQuestion.CATEGORY_CHOICES
        ]
        return Response({
            'categories': categories,
            'total_count': len(categories)
        })

    @action(detail=False, methods=['get'])
    def available_questions(self, request):
        """Get active questions with optional category filtering"""
        category = request.query_params.get('category')
        questions = AiQuestion.get_active_questions(category=category)
        serializer = AiQuestionListSerializer(questions, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='by-category/(?P<category>[^/.]+)')
    def questions_by_category(self, request, category=None):
        """Get questions filtered by specific category"""
        if not category:
            return Response({'error': 'Category is required'}, status=400)
        
        # Validate category exists in choices
        valid_categories = [choice[0] for choice in AiQuestion.CATEGORY_CHOICES]
        if category.upper() not in valid_categories:
            return Response({
                'error': f'Invalid category. Valid options: {valid_categories}'
            }, status=400)
        
        questions = AiQuestion.get_active_questions(category=category.upper())
        serializer = AiQuestionListSerializer(questions, many=True)
        return Response({
            'category': category.upper(),
            'count': len(questions),
            'questions': serializer.data
        })

    @action(detail=False, methods=['post'])
    def select_question(self, request):
        """Process user question selection"""
        try:
            serializer = AiChatCreateSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            
            question = serializer.validated_data['question']
            start_time = time.time()
            
            generated_response = None
            user_data = None

            if question.is_dynamic:
                user_data = self._get_user_data_by_logic(request.user, question.logic_type)
                generated_response = self._generate_dynamic_response(question.response_template, user_data)

            processing_time = time.time() - start_time
            
            with transaction.atomic():
                chat, created = AiChat.objects.get_or_create(
                    user=request.user,
                    question=question,
                    defaults={
                        'generated_response': generated_response,
                        'user_data': user_data,
                        'processing_time': processing_time,
                        'status': 'COMPLETED'
                    }
                )
                
                if not created:
                    # Update existing record
                    chat.generated_response = generated_response
                    chat.user_data = user_data
                    chat.processing_time = processing_time
                    chat.status = 'COMPLETED'
                    chat.save()
            
            self._invalidate_user_cache(request.user.id)

            return Response(AiChatSerializer(chat).data, status=201)
            
        except (rest_framework_exceptions.APIException, rest_framework_exceptions.ValidationError):
            raise
        except Exception as e:
            logger.error(f"Error in select_question: {str(e)}")
            return Response(
                {'error': 'Failed to process question selection'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _get_user_data_by_logic(self, user, logic_type):
        """Get user data based on logic type"""
        logic_map = {
            'spending_summary': self._get_spending_summary,
            'category_analysis': self._get_category_analysis,
            'trend_analysis': self._get_trend_analysis,
            'budget_analysis': self._get_budget_analysis,
            'weekly_summary': self._get_weekly_summary,
        }
        
        logic_func = logic_map.get(logic_type, self._get_spending_summary)
        return logic_func(user)

    def _get_spending_summary(self, user, days=30):
        """Basic spending summary"""
        cache_key = f'spending_summary_{user.id}_{days}'
        data = cache.get(cache_key)
        
        if data is None:
            start_date = timezone.now() - timedelta(days=days)
            
            # Filter only expense transactions
            txns = Transaction.objects.select_related('category', 'type').filter(
                user=user, 
                created_at__gte=start_date,
                type__name='expense'
            )
            total = float(txns.aggregate(total=Sum('amount'))['total'] or 0)
            count = txns.count()
            
            # Get top category for spending summary
            category_data = txns.values('category__name').annotate(total=Sum('amount')).order_by('-total')
            top_category = 'Other'
            top_amount = 0
            categories = {}
            
            if category_data:
                for item in category_data:
                    cat_name = item['category__name'] if item['category__name'] else 'Other'
                    categories[cat_name] = float(item['total'])
                
                top_category = list(categories.keys())[0] if categories else 'Other'
                top_amount = list(categories.values())[0] if categories else 0
            
            data = {
                'total': total,
                'transaction_count': count,
                'daily_avg': round(total / days, 2) if days > 0 else 0,
                'categories': categories,
                'top_category': top_category,
                'top_amount': top_amount,
                'period_days': days,
                'logic_type': 'spending_summary'
            }
            cache.set(cache_key, data, 900)
        
        return data

    def _get_category_analysis(self, user, days=30):
        """Category breakdown analysis"""
        cache_key = f'category_analysis_{user.id}_{days}'
        data = cache.get(cache_key)
        
        if data is None:
            start_date = timezone.now() - timedelta(days=days)
            
            # Filter only expense transactions
            txns = Transaction.objects.select_related('category', 'type').filter(
                user=user, 
                created_at__gte=start_date,
                type__name='expense'
            )
            category_data = txns.values('category__name').annotate(total=Sum('amount'))
            
            categories = {}
            for item in category_data:
                cat_name = item['category__name'] if item['category__name'] else 'Other'
                categories[cat_name] = float(item['total'])
            
            total = sum(categories.values())
            top_category = max(categories, key=categories.get) if categories else 'Other'
            top_amount = categories.get(top_category, 0)
            
            data = {
                'total': total,
                'categories': categories,
                'top_category': top_category,
                'top_amount': top_amount,
                'category_count': len(categories),
                'period_days': days,
                'logic_type': 'category_analysis'
            }
            cache.set(cache_key, data, 900)
        
        return data

    def _get_trend_analysis(self, user, days=30):
        """Trend comparison analysis"""
        cache_key = f'trend_analysis_{user.id}_{days}'
        data = cache.get(cache_key)
        
        if data is None:
            now = timezone.now()
            current_start = now - timedelta(days=days)
            previous_start = now - timedelta(days=days*2)
            
            # Filter only expense transactions
            current_total = float(Transaction.objects.filter(
                user=user, 
                created_at__gte=current_start,
                type__name='expense'
            ).aggregate(total=Sum('amount'))['total'] or 0)
            
            previous_total = float(Transaction.objects.filter(
                user=user, 
                created_at__gte=previous_start, 
                created_at__lt=current_start,
                type__name='expense'
            ).aggregate(total=Sum('amount'))['total'] or 0)
            
            percentage_change = ((current_total - previous_total) / previous_total * 100) if previous_total > 0 else 0
            trend = 'increased' if percentage_change > 0 else 'decreased' if percentage_change < 0 else 'stable'
            
            data = {
                'current_total': current_total,
                'previous_total': previous_total,
                'percentage_change': round(abs(percentage_change), 2),
                'trend': trend,
                'period_days': days,
                'logic_type': 'trend_analysis'
            }
            cache.set(cache_key, data, 900)
        
        return data

    def _get_budget_analysis(self, user, days=30):
        """Budget vs spending analysis"""
        cache_key = f'budget_analysis_{user.id}_{days}'
        data = cache.get(cache_key)
        
        if data is None:
            start_date = timezone.now() - timedelta(days=days)
            
            # Filter only expense transactions
            total_spent = float(Transaction.objects.filter(
                user=user, 
                created_at__gte=start_date,
                type__name='expense'
            ).aggregate(total=Sum('amount'))['total'] or 0)
            
            estimated_budget = total_spent * 1.2
            budget_usage = round((total_spent / estimated_budget * 100), 2) if estimated_budget > 0 else 0
            
            data = {
                'total_spent': total_spent,
                'estimated_budget': estimated_budget,
                'budget_usage': budget_usage,
                'remaining_budget': estimated_budget - total_spent,
                'period_days': days,
                'logic_type': 'budget_analysis'
            }
            cache.set(cache_key, data, 900)
        
        return data

    def _get_weekly_summary(self, user, days=7):
        """Weekly spending pattern"""
        cache_key = f'weekly_summary_{user.id}_{days}'
        data = cache.get(cache_key)
        
        if data is None:
            start_date = timezone.now() - timedelta(days=days)
            
            # Filter only expense transactions
            txns = Transaction.objects.filter(
                user=user, 
                created_at__gte=start_date,
                type__name='expense'
            )
            weekend_total = float(txns.filter(created_at__week_day__in=[1, 7]).aggregate(total=Sum('amount'))['total'] or 0)
            total = float(txns.aggregate(total=Sum('amount'))['total'] or 0)
            weekday_total = total - weekend_total
            
            data = {
                'total': total,
                'weekend_spending': weekend_total,
                'weekday_spending': weekday_total,
                'weekend_percentage': round((weekend_total / total * 100), 2) if total > 0 else 0,
                'period_days': days,
                'logic_type': 'weekly_summary'
            }
            cache.set(cache_key, data, 900)
        
        return data

    def _get_category_advice(self, category):
        """Get advice based on category"""
        advice_map = {
            "Food": "Try meal planning and cooking at home to reduce food expenses.",
            "Travel": "Consider using public transport or carpooling to save on travel costs.",
            "Shopping": "Create a shopping list and stick to it to avoid impulse purchases.",
            "Entertainment": "Look for free or low-cost entertainment options in your area.",
            "Bills": "Review your subscriptions and cancel unused services."
        }
        return advice_map.get(category, "Try to track and reduce unnecessary spending in this category.")

    def _generate_dynamic_response(self, template, user_data):
        """Generate response using template and data"""
        try:
            if not user_data:
                return "No data available for analysis."

            import string
            formatter = string.Formatter()
            field_names = [field_name for _, field_name, _, _ in formatter.parse(template) if field_name]
            
            safe_data = {}
            for field in field_names:
                if field in user_data:
                    value = user_data[field]
                    if isinstance(value, float):
                        safe_data[field] = int(value) if value.is_integer() else round(value, 2)
                    else:
                        safe_data[field] = value
                else:
                    safe_data[field] = 'N/A'
            
            # Handle category data formatting
            if 'categories' in user_data and user_data['categories']:
                categories = user_data['categories']
                category_data = "\n".join([
                    f"- {cat}: ₹{amount:.0f}" for cat, amount in categories.items()
                ])
                safe_data['category_data'] = category_data
            else:
                safe_data['category_data'] = 'No category breakdown available'
            
            # Handle advice
            if 'top_category' in user_data and user_data['top_category'] != 'N/A':
                safe_data['advice'] = self._get_category_advice(user_data['top_category'])
            else:
                safe_data['advice'] = 'Track your expenses by category for better insights.'
            
            # Ensure all required fields have values
            if 'total' not in safe_data:
                safe_data['total'] = user_data.get('total', 0)
            if 'top_category' not in safe_data:
                safe_data['top_category'] = user_data.get('top_category', 'Other')
            if 'top_amount' not in safe_data:
                safe_data['top_amount'] = user_data.get('top_amount', 0)
            
            return template.format(**safe_data)
            
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}")
            logger.error(f"Template: {template}")
            logger.error(f"User data: {user_data}")
            return "Error generating response. Please try again."
