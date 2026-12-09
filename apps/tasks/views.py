from django.db.models import Q
from rest_framework import generics, permissions, views, status, response
from rest_framework.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404

from .models import Task
from .serializers import TaskSerializer, TaskMaterialSerializer
from .services import change_task_status


class AcceptTaskView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, task_id):
        task = get_object_or_404(Task, id=task_id)
        if task.client != request.user:
            return response.Response({"detail": "Вы не являетесь заказчиком"}, status=status.HTTP_403_FORBIDDEN)
        if task.status != 'review':
            return response.Response({"detail": "Нельзя принять задачу в текущем статусе"}, status=status.HTTP_400_BAD_REQUEST)
        change_task_status(task, 'closed', request.user, "Заказчик подтвердил выполнение")
        return response.Response({"status": "closed", "detail": "Задача закрыта"}, status=status.HTTP_200_OK)


class RevisionTaskView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, task_id):
        task = get_object_or_404(Task, id=task_id)
        if task.client != request.user:
            return response.Response({"detail": "Вы не являетесь заказчиком"}, status=status.HTTP_403_FORBIDDEN)
        if task.status != 'review':
            return response.Response({"detail": "Нельзя отправить на доработку в текущем статусе"}, status=status.HTTP_400_BAD_REQUEST)
        change_task_status(task, 'work', request.user, "Отправлено на доработку")
        return response.Response({"status": "work", "detail": "Задача отправлена на доработку"}, status=status.HTTP_200_OK)


class TaskListCreateView(generics.ListCreateAPIView):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        role = self.request.query_params.get('role')
        qs = Task.objects.all()

        if role == 'executor':
            qs = qs.filter(status='search')
        elif role == 'customer':
            qs = qs.filter(client=user)
        elif role == 'executor_my':
            qs = qs.filter(executor=user)
        else:
            # Черновики скрыты у всех, кроме их автора.
            qs = qs.exclude(status='draft').filter(
                Q(client=user) | Q(status__in=('search', 'work', 'delivered', 'review', 'dispute', 'closed', 'cancelled'))
            )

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
        if not hasattr(self.request.user, 'client_profile'):
            raise PermissionDenied("Только заказчик может создавать задачи")
        serializer.save(client=self.request.user, status='draft')


class TaskDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Task.objects.all()
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Task.objects.all()
        if user.is_superuser:
            return qs
        if getattr(user, 'role', None) == 'moderator':
            return qs
        return qs.exclude(status='draft').union(qs.filter(client=user), qs.filter(executor=user))

    def perform_update(self, serializer):
        task = self.get_object()
        if task.client != self.request.user:
            raise PermissionDenied("Вы не можете редактировать эту задачу")
        if task.status not in ('draft', 'search'):
            raise PermissionDenied("Нельзя редактировать задачу в текущем статусе")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.client != self.request.user:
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
        if task.status == 'draft' and task.client != user:
            raise PermissionDenied("Черновик доступен только его создателю")
        if task.status != 'draft':
            return task.results.all()
        if task.client == user:
            return task.results.all()
        return task.results.none()


class DeliverTaskView(generics.CreateAPIView):
    serializer_class = TaskMaterialSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        task = get_object_or_404(Task, id=self.kwargs['task_id'])
        if task.executor != self.request.user:
            raise PermissionDenied("Вы не являетесь исполнителем")
        if task.status != 'work':
            raise PermissionDenied("Задача не в статусе 'В работе'")
        serializer.save(task=task)
        change_task_status(task, 'review', self.request.user, "Исполнитель сдал результат")


class PublishTaskView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, task_id):
        task = get_object_or_404(Task, id=task_id)
        if task.client != request.user:
            return response.Response({"detail": "Вы не являетесь владельцем этой задачи"}, status=status.HTTP_403_FORBIDDEN)
        if task.status != 'draft':
            return response.Response({"detail": "Можно опубликовать только черновик"}, status=status.HTTP_400_BAD_REQUEST)
        change_task_status(task, 'search', request.user, "Задача опубликована")
        return response.Response({"status": "search", "detail": "Задача опубликована"}, status=status.HTTP_200_OK)
