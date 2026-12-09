from rest_framework import serializers
from .models import User, ClientProfile, ExecutorProfile


class UserSerializer(serializers.ModelSerializer):
    client_profile = serializers.PrimaryKeyRelatedField(read_only=True)
    executor_profile = serializers.PrimaryKeyRelatedField(read_only=True)
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'username', 'email', 'first_name', 'last_name', 'full_name', 'phone', 'avatar',
            'role', 'is_superuser', 'client_profile', 'executor_profile',
        )
        read_only_fields = ('id', 'role', 'is_superuser')

    def get_full_name(self, user):
        return user.get_full_name() or user.username


class PublicUserSerializer(serializers.ModelSerializer):
    """Публичный профиль исполнителя/заказчика для просмотра другими пользователями."""

    full_name = serializers.SerializerMethodField()
    bio = serializers.SerializerMethodField()
    is_customer = serializers.SerializerMethodField()
    is_executor = serializers.SerializerMethodField()
    stats = serializers.SerializerMethodField()
    member_since = serializers.DateTimeField(source='date_joined', read_only=True)

    class Meta:
        model = User
        fields = (
            'id', 'username', 'first_name', 'last_name', 'full_name', 'email', 'phone',
            'avatar', 'role', 'bio', 'is_customer', 'is_executor', 'stats', 'member_since',
        )

    def get_full_name(self, user):
        return user.get_full_name() or user.username

    def get_bio(self, user):
        profile = getattr(user, 'executor_profile', None)
        return profile.bio if profile else ''

    def get_is_customer(self, user):
        return hasattr(user, 'client_profile')

    def get_is_executor(self, user):
        return hasattr(user, 'executor_profile')

    def get_stats(self, user):
        executor_tasks = user.tasks_as_executor
        return {
            'tasks_completed': executor_tasks.filter(status='closed').count(),
            'tasks_in_progress': executor_tasks.filter(status__in=('work', 'review', 'dispute')).count(),
            'responses_count': user.responses.count(),
            'tasks_created': user.taskrs_as_client.count(),
        }


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    role = serializers.ChoiceField(choices=('customer', 'executor'), write_only=True, default='customer')

    class Meta:
        model = User
        fields = ('username', 'email', 'password', 'first_name', 'last_name', 'phone', 'avatar', 'role')
        extra_kwargs = {
            'phone': {'required': False},
            'avatar': {'required': False},
        }

    def create(self, validated_data):
        role = validated_data.pop('role', 'customer')
        user = User.objects.create_user(**validated_data, role=role)
        if role == 'executor':
            ExecutorProfile.objects.create(user=user)
        else:
            ClientProfile.objects.create(user=user)
        return user
