from rest_framework import serializers
from django.db.models import Count
from .model import AiQuestion, AiChat


class AiQuestionSerializer(serializers.ModelSerializer):
    usage_count = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = AiQuestion
        fields = [
            'id', 'question', 'category', 'response_template', 'logic_type',
            'is_active', 'is_dynamic', 'usage_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'usage_count']

    def validate(self, data):
        """Validate dynamic questions have logic_type"""
        if data.get('is_dynamic', True) and not data.get('logic_type'):
            raise serializers.ValidationError({
                'logic_type': 'Dynamic questions must have a logic_type'
            })
        return data


class AiQuestionListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing questions to users"""
    class Meta:
        model = AiQuestion
        fields = ['id', 'question', 'category', 'logic_type', 'is_dynamic']


class AiChatSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    question_text = serializers.CharField(source='question.question', read_only=True)
    category = serializers.CharField(source='question.category', read_only=True)
    response_text = serializers.SerializerMethodField()

    class Meta:
        model = AiChat
        fields = [
            'id', 'user', 'user_name', 'question', 'question_text',
            'category', 'response_text',
            'processing_time', 'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'processing_time']

    def get_response_text(self, obj):
        return obj.generated_response or obj.question.response_template


class AiChatCreateSerializer(serializers.Serializer):
    """Serializer for creating chat responses"""
    question_id = serializers.UUIDField()
    
    def validate_question_id(self, value):
        try:
            question = AiQuestion.objects.get(id=value, is_active=True)
            return value
        except AiQuestion.DoesNotExist:
            raise serializers.ValidationError("Question not found or inactive")
    
    def validate(self, data):
        question_id = data.get('question_id')
        try:
            question = AiQuestion.objects.get(id=question_id, is_active=True)
            data['question'] = question
            return data
        except AiQuestion.DoesNotExist:
            raise serializers.ValidationError({"question_id": "Question not found or inactive"})
