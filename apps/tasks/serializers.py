from django.utils.text import slugify
from rest_framework import serializers

from apps.users.serializers import UserSerializer
from .models import Dispute, Task, TaskHistory, TaskMaterial


class TaskHistorySerializer(serializers.ModelSerializer):
    changed_by = UserSerializer(read_only=True)

    class Meta:
        model = TaskHistory
        fields = ('id', 'from_status', 'to_status', 'changed_by', 'comment', 'created_at')


class DisputeSerializer(serializers.ModelSerializer):
    opened_by = UserSerializer(read_only=True)
    resolved_by = UserSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Dispute
        fields = (
            'id', 'reason', 'status', 'status_display', 'decision', 'resolution',
            'opened_by', 'resolved_by', 'opened_at', 'resolved_at',
        )


class TaskSerializer(serializers.ModelSerializer):
    client = UserSerializer(read_only=True)
    executor = UserSerializer(read_only=True)
    disputes = DisputeSerializer(many=True, read_only=True)
    history = TaskHistorySerializer(many=True, read_only=True)
    my_response = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = '__all__'
        read_only_fields = ('id', 'client', 'executor', 'created_at', 'updated_at', 'status')

    def get_my_response(self, task):
        """Отклик текущего пользователя на эту задачу (если он есть)."""
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return None
        response = task.responses.filter(executor=user).first()
        if response is None:
            return None
        return {
            'id': response.id,
            'status': response.status,
            'status_display': response.get_status_display(),
            'proposed_price': str(response.proposed_price),
            'proposed_deadline': response.proposed_deadline,
            'comment': response.comment,
            'created_at': response.created_at,
        }

    def generate_unique_slug(self, title, instance=None):
        """Генерирует уникальный slug на основе title."""
        base_slug = slugify(title) or 'task'
        slug = base_slug
        counter = 1
        while Task.objects.filter(slug=slug).exclude(pk=instance.pk if instance else None).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1
        return slug

    def create(self, validated_data):
        if not validated_data.get('slug'):
            validated_data['slug'] = self.generate_unique_slug(validated_data.get('title', ''))
        return super().create(validated_data)

    def update(self, instance, validated_data):
        title_changed = 'title' in validated_data and validated_data['title'] != instance.title
        slug_provided = 'slug' in validated_data
        slug_value = validated_data.get('slug')

        if title_changed:
            if not slug_provided or not slug_value or slug_value == instance.slug:
                validated_data['slug'] = self.generate_unique_slug(validated_data['title'], instance)
        else:
            if slug_provided and not slug_value:
                validated_data['slug'] = self.generate_unique_slug(instance.title, instance)

        return super().update(instance, validated_data)


class TaskMaterialSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskMaterial
        fields = ('id', 'task', 'title', 'result_file', 'url', 'created_at')
        read_only_fields = ('id', 'task', 'created_at')

    def validate_title(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Название не может быть пустым")
        return value

    def validate(self, data):
        if not data.get('result_file') and not data.get('url'):
            raise serializers.ValidationError("Необходимо указать файл или ссылку")
        return data
