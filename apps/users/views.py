from rest_framework import generics, permissions

from .models import User
from .serializers import PublicUserSerializer, RegisterSerializer, UserSerializer


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class UserDetailView(generics.RetrieveAPIView):
    """Публичный профиль пользователя (например, исполнителя, откликнувшегося на задачу)."""

    queryset = User.objects.select_related('client_profile', 'executor_profile')
    serializer_class = PublicUserSerializer
    permission_classes = [permissions.IsAuthenticated]
