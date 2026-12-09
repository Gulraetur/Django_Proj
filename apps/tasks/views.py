from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, response, status, views
from rest_framework.exceptions import PermissionDenied

from apps.users.models import ClientProfile
from .models import Task
from .serializers import TaskMaterialSerializer, TaskSerializer
from .services import change_task_status


class AcceptTaskView(views.APIView):
    """Заказчик принимает результат: review -> closed."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, task_id):
        task = get_object_or_404(Task, id=task_id)
        if task.client_id != request.user.id:
            return response.Response({"detail": "Вы не являетесь заказчиком"}, status=status.HTTP_403_FORBIDDEN)
        if task.status != 'review':
            return response.Response(
                {"detail": "Принять результат можно только на этапе приёмки"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        change_task_status(task, 'closed', request.user, "Заказчик подтвердил выполнение")
        return response.Response({"status": "closed", "detail": "Задача закрыта"}, status=status.HTTP_200_OK)


class RevisionTaskView(views.APIView):
    """Заказчик отправляет результат на доработку: review -> work."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, task_id):
        task = get_object_or_404(Task, id=task_id)
        if task.client_id != request.user.id:
            return response.Response({"detail": "Вы не являетесь заказчиком"}, status=status.HTTP_403_FORBIDDEN)
        if task.status != 'review':
            return response.Response(
                {"detail": "Отправить на доработку можно только на этапе приёмки"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        comment = (request.data.get('comment') or '').strip()
        change_task_status(
            task, 'work', request.user,
            f"Отправлено на доработку. {comment}" if comment else "Отправлено на доработку",
        )
        return response.Response({"status": "work", "detail": "Задача отправлена на доработку"}, status=status.HTTP_200_OK)


class TaskListCreateView(generics.ListCreateAPIView):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        role = self.request.query_params.get('role')
        qs = Task.objects.select_related('client', 'executor').prefetch_related('disputes', 'history')

        if role == 'executor':
            # Лента задач, на которые можно откликнуться.
            qs = qs.filter(status='search').exclude(client=user)
        elif role == 'customer':
            # Профиль заказчика: все его задачи, включая черновики и закрытые.
            qs = qs.filter(client=user)
        elif role == 'executor_my':
            # Профиль исполнителя: задачи, на которые он назначен.
            qs = qs.filter(executor=user)
        else:
            # Каталог: только задачи, на которые ещё можно откликнуться.
            qs = qs.filter(status='search')

        search = self.request.query_params.get('search')
        category = self.request.query_params.get('category')
        task_status = self.request.query_params.get('status')
        min_budget = self.request.query_params.get('min_budget')
        max_budget = self.request.query_params.get('max_budget')
        if search:
            qs = qs.filter(title__icontains=search)
        if category:
            qs = qs.filter(category=category)
        if task_status:
            qs = qs.filter(status=task_status)
        if min_budget:
            qs = qs.filter(budget__gte=min_budget)
        if max_budget:
            qs = qs.filter(budget__lte=max_budget)
        return qs.distinct()

    def perform_create(self, serializer):
        user = self.request.user
        if getattr(user, 'role', None) != 'customer':
            raise PermissionDenied("Создавать задачи может только заказчик")
        ClientProfile.objects.get_or_create(user=user)
        serializer.save(client=user, status='draft')


class TaskDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Task.objects.select_related('client', 'executor').prefetch_related('disputes', 'history')
        if user.is_superuser or getattr(user, 'role', None) == 'moderator':
            return qs
        # В каталоге видны только задачи в поиске исполнителя. Черновики и
        # задачи в работе/на приёмке/закрытые видят только их участники.
        return qs.filter(Q(client=user) | Q(executor=user) | Q(status='search')).distinct()

    def perform_update(self, serializer):
        task = self.get_object()
        if task.client_id != self.request.user.id:
            raise PermissionDenied("Вы не можете редактировать эту задачу")
        if task.status not in ('draft', 'search'):
            raise PermissionDenied("Нельзя редактировать задачу в текущем статусе")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.client_id != self.request.user.id:
            raise PermissionDenied("Вы не можете удалить эту задачу")
        if instance.status not in ('draft', 'search'):
            raise PermissionDenied("Нельзя удалить задачу в текущем статусе")
        instance.delete()


class TaskMaterialsView(generics.ListAPIView):
    serializer_class = TaskMaterialSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        task = get_object_or_404(Task, id=self.kwargs['task_id'])
        user = self.request.user
        is_moderator = user.is_superuser or getattr(user, 'role', None) == 'moderator'
        if not is_moderator and user.id not in (task.client_id, task.executor_id):
            raise PermissionDenied("Материалы доступны только участникам задачи")
        return task.results.all()


class DeliverTaskView(generics.CreateAPIView):
    serializer_class = TaskMaterialSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        task = get_object_or_404(Task, id=self.kwargs['task_id'])
        if task.executor_id != self.request.user.id:
            raise PermissionDenied("Вы не являетесь исполнителем этой задачи")
        if task.status != 'work':
            raise PermissionDenied("Задача не в статусе 'В работе'")
        serializer.save(task=task)
        change_task_status(task, 'review', self.request.user, "Исполнитель сдал результат")


class PublishTaskView(views.APIView):
    """Публикация черновика: draft -> search."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, task_id):
        task = get_object_or_404(Task, id=task_id)
        if task.client_id != request.user.id:
            return response.Response({"detail": "Вы не являетесь владельцем этой задачи"}, status=status.HTTP_403_FORBIDDEN)
        if task.status != 'draft':
            return response.Response({"detail": "Можно опубликовать только черновик"}, status=status.HTTP_400_BAD_REQUEST)
        change_task_status(task, 'search', request.user, "Задача опубликована")
        return response.Response({"status": "search", "detail": "Задача опубликована"}, status=status.HTTP_200_OK)


class CancelTaskView(views.APIView):
    """Заказчик отменяет задачу до назначения исполнителя."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, task_id):
        task = get_object_or_404(Task, id=task_id)
        if task.client_id != request.user.id:
            return response.Response({"detail": "Вы не являетесь заказчиком"}, status=status.HTTP_403_FORBIDDEN)
        if task.status not in ('draft', 'search'):
            return response.Response(
                {"detail": "Отменить можно только черновик или задачу в поиске исполнителя. "
                           "Для задачи в работе откройте спор."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        comment = (request.data.get('comment') or '').strip()
        change_task_status(task, 'cancelled', request.user, comment or "Задача отменена заказчиком")
        return response.Response({"status": "cancelled", "detail": "Задача отменена"}, status=status.HTTP_200_OK)
