from rest_framework import serializers

from apps.users.serializers import UserSerializer
from apps.tasks.models import Task
from .models import Response


class ResponseTaskSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Task
        fields = ('id', 'title', 'status', 'status_display', 'budget', 'deadline', 'slug')


class ResponseSerializer(serializers.ModelSerializer):
    executor = UserSerializer(read_only=True)
    task = ResponseTaskSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Response
        fields = '__all__'
        read_only_fields = ('id', 'executor', 'task', 'created_at', 'status')

    def validate_proposed_price(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError("Предложенная цена должна быть больше 0")
        return value
