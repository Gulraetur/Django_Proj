from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status, views
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.tasks.models import Task
from apps.tasks.services import assign_executor
from apps.users.models import ExecutorProfile
from .models import Response as TaskResponse
from .serializers import ResponseSerializer


class ResponseCreateView(generics.CreateAPIView):
    """Отклик на опубликованную задачу. Доступен любому авторизованному пользователю."""

    serializer_class = ResponseSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        task = get_object_or_404(Task, id=self.kwargs['task_id'])
        user = self.request.user

        if getattr(user, 'role', None) != 'executor':
            raise PermissionDenied("Откликаться на задачи может только исполнитель")
        if task.client_id == user.id:
            raise PermissionDenied("Нельзя откликаться на свою задачу")
        if task.status != 'search':
            raise PermissionDenied("Откликаться можно только на задачи в поиске исполнителя")
        if TaskResponse.objects.filter(task=task, executor=user).exists():
            raise PermissionDenied("Вы уже откликнулись на эту задачу")

        # Пользователь может быть и заказчиком, и исполнителем: профиль
        # исполнителя создаётся при первом отклике автоматически.
        ExecutorProfile.objects.get_or_create(user=user)
        serializer.save(task=task, executor=user, status='pending')


class MyResponsesView(generics.ListAPIView):
    serializer_class = ResponseSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            TaskResponse.objects
            .filter(executor=self.request.user)
            .select_related('task', 'executor')
            .order_by('-created_at')
        )


class TaskResponsesView(generics.ListAPIView):
    serializer_class = ResponseSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        task = get_object_or_404(Task, id=self.kwargs['task_id'])
        user = self.request.user
        is_moderator = user.is_superuser or getattr(user, 'role', None) == 'moderator'
        if task.client_id != user.id and not is_moderator:
            raise PermissionDenied("Вы не можете просматривать отклики на эту задачу")
        return (
            TaskResponse.objects
            .filter(task=task)
            .select_related('task', 'executor')
            .order_by('created_at')
        )


class ResponseAcceptRejectView(views.APIView):
    """Заказчик принимает отклик (назначает исполнителя) или отклоняет его."""

    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        return self._handle(request, pk)

    def put(self, request, pk):
        return self._handle(request, pk)

    def _handle(self, request, pk):
        task_response = get_object_or_404(
            TaskResponse.objects.select_related('task', 'executor'), pk=pk,
        )
        task = task_response.task

        if task.client_id != request.user.id:
            raise PermissionDenied("Вы не можете управлять этим откликом")
        if task.status != 'search':
            return Response(
                {'detail': 'Управлять откликами можно только на этапе поиска исполнителя'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        action = (request.data.get('action') or '').strip().lower()
        if action == 'accept':
            if task_response.status == 'rejected':
                return Response({'detail': 'Нельзя принять отклонённый отклик'}, status=status.HTTP_400_BAD_REQUEST)
            assign_executor(task, task_response.executor, request.user)
            return Response(
                {
                    'detail': f'Исполнитель {task_response.executor.username} назначен на задачу',
                    'task_status': 'work',
                    'response_status': 'accepted',
                },
                status=status.HTTP_200_OK,
            )
        if action == 'reject':
            if task_response.status == 'accepted':
                return Response({'detail': 'Нельзя отклонить принятый отклик'}, status=status.HTTP_400_BAD_REQUEST)
            task_response.status = 'rejected'
            task_response.save(update_fields=('status',))
            return Response(
                {'detail': 'Отклик отклонён', 'task_status': task.status, 'response_status': 'rejected'},
                status=status.HTTP_200_OK,
            )
        return Response(
            {'detail': 'Неверное действие. Используйте accept или reject.'},
            status=status.HTTP_400_BAD_REQUEST,
        )
