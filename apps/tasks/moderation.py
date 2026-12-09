from datetime import timedelta

import numpy as np
import pandas as pd
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, serializers, status, views
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from .models import Dispute, Task, TaskHistory


class IsModerator(permissions.BasePermission):
    message = 'Доступ разрешён только модератору.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_superuser or getattr(user, 'role', None) == 'moderator'))


class DisputeOpenSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=5000, trim_whitespace=True)


class DisputeResolveSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=Dispute.DECISION_CHOICES)
    resolution = serializers.CharField(max_length=5000, trim_whitespace=True)


class OpenDisputeView(views.APIView):
    """Открыть спор может любой участник задачи (заказчик или исполнитель)."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, task_id):
        serializer = DisputeOpenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            task = get_object_or_404(Task.objects.select_for_update(), pk=task_id)

            if request.user.pk not in (task.client_id, task.executor_id):
                raise PermissionDenied('Открыть спор могут только заказчик или исполнитель этой задачи.')
            if task.disputes.filter(status='open').exists():
                return Response({'detail': 'По этой задаче уже есть открытый спор.'}, status=status.HTTP_409_CONFLICT)
            if task.status not in ('work', 'review'):
                return Response(
                    {'detail': 'Спор можно открыть только по задаче в работе или на приёмке.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            old_status = task.status
            reason = serializer.validated_data['reason']
            task.status = 'dispute'
            task.save(update_fields=('status', 'updated_at'))
            TaskHistory.objects.create(
                task=task,
                from_status=old_status,
                to_status='dispute',
                changed_by=request.user,
                comment=f'Открыт спор: {reason}',
            )
            dispute = Dispute.objects.create(task=task, opened_by=request.user, reason=reason)

        return Response(
            {
                'id': dispute.id,
                'status': dispute.status,
                'task_id': task.id,
                'task_status': task.status,
                'detail': 'Спор передан модераторам.',
            },
            status=status.HTTP_201_CREATED,
        )


class DisputeListView(views.APIView):
    permission_classes = [permissions.IsAuthenticated, IsModerator]

    def get(self, request):
        dispute_status = request.query_params.get('status', 'open')
        if dispute_status not in ('open', 'resolved', 'all'):
            return Response({'detail': 'Укажите open, resolved или all.'}, status=status.HTTP_400_BAD_REQUEST)
        disputes = Dispute.objects.select_related('task', 'opened_by', 'resolved_by').all()
        if dispute_status != 'all':
            disputes = disputes.filter(status=dispute_status)
        return Response([{
            'id': dispute.id,
            'task_id': dispute.task_id,
            'task_title': dispute.task.title,
            'task_status': dispute.task.status,
            'client': dispute.task.client.username,
            'client_id': dispute.task.client_id,
            'executor': dispute.task.executor.username if dispute.task.executor else None,
            'executor_id': dispute.task.executor_id,
            'opened_by': dispute.opened_by.username if dispute.opened_by else None,
            'reason': dispute.reason,
            'status': dispute.status,
            'decision': dispute.decision,
            'resolution': dispute.resolution,
            'opened_at': dispute.opened_at,
            'resolved_at': dispute.resolved_at,
        } for dispute in disputes])


class ResolveDisputeView(views.APIView):
    permission_classes = [permissions.IsAuthenticated, IsModerator]

    def post(self, request, dispute_id):
        serializer = DisputeResolveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            dispute = get_object_or_404(
                Dispute.objects.select_for_update().select_related('task'), pk=dispute_id,
            )
            if dispute.status != 'open':
                return Response({'detail': 'Этот спор уже решён.'}, status=status.HTTP_409_CONFLICT)
            task = Task.objects.select_for_update().get(pk=dispute.task_id)
            old_status = task.status
            decision = serializer.validated_data['decision']
            new_status = {'complete_task': 'closed', 'return_to_work': 'work', 'cancel_task': 'cancelled'}[decision]
            now = timezone.now()
            task.status = new_status
            task.save(update_fields=('status', 'updated_at'))
            dispute.status = 'resolved'
            dispute.decision = decision
            dispute.resolution = serializer.validated_data['resolution']
            dispute.resolved_by = request.user
            dispute.resolved_at = now
            dispute.save(update_fields=('status', 'decision', 'resolution', 'resolved_by', 'resolved_at'))
            TaskHistory.objects.create(
                task=task, from_status=old_status, to_status=new_status,
                changed_by=request.user,
                comment=f'Решение модератора по спору #{dispute.pk}: {dispute.get_decision_display()}. {dispute.resolution}',
            )
        return Response({'id': dispute.id, 'status': dispute.status, 'task_status': new_status})


class DisputeReportView(views.APIView):
    permission_classes = [permissions.IsAuthenticated, IsModerator]

    def get(self, request):
        try:
            days = int(request.query_params.get('days', 30))
        except (TypeError, ValueError):
            return Response({'detail': 'Параметр days должен быть числом от 7 до 365.'}, status=status.HTTP_400_BAD_REQUEST)
        if not 7 <= days <= 365:
            return Response({'detail': 'Параметр days должен быть в диапазоне от 7 до 365.'}, status=status.HTTP_400_BAD_REQUEST)

        start = timezone.now() - timedelta(days=days - 1)
        disputes = Dispute.objects.filter(opened_at__gte=start)
        rows = list(disputes.values('opened_at', 'resolved_at', 'status', 'decision'))
        frame = pd.DataFrame.from_records(rows, columns=['opened_at', 'resolved_at', 'status', 'decision'])
        dates = pd.date_range(start=start.date(), end=timezone.localdate(), freq='D')

        if frame.empty:
            opened_counts = pd.Series(0, index=dates, dtype='int64')
            resolved_counts = pd.Series(0, index=dates, dtype='int64')
            avg_resolution_hours = 0.0
        else:
            frame['opened_day'] = pd.to_datetime(frame['opened_at']).dt.date
            opened_counts = frame.groupby('opened_day').size()
            opened_counts.index = pd.to_datetime(opened_counts.index)
            opened_counts = opened_counts.reindex(dates, fill_value=0)

            resolved_frame = frame[frame['resolved_at'].notna()].copy()
            if resolved_frame.empty:
                resolved_counts = pd.Series(0, index=dates, dtype='int64')
                avg_resolution_hours = 0.0
            else:
                resolved_frame['resolved_day'] = pd.to_datetime(resolved_frame['resolved_at']).dt.date
                resolved_counts = resolved_frame.groupby('resolved_day').size()
                resolved_counts.index = pd.to_datetime(resolved_counts.index)
                resolved_counts = resolved_counts.reindex(dates, fill_value=0)
                durations = (pd.to_datetime(resolved_frame['resolved_at']) - pd.to_datetime(resolved_frame['opened_at'])).dt.total_seconds().to_numpy() / 3600
                avg_resolution_hours = float(np.mean(durations)) if len(durations) else 0.0

        by_decision = frame[frame['decision'].notna() & (frame['decision'] != '')]['decision'].value_counts()
        return Response({
            'period_days': days,
            'total': len(rows),
            'open': sum(row['status'] == 'open' for row in rows),
            'resolved': sum(row['status'] == 'resolved' for row in rows),
            'resolution_rate': round(sum(row['status'] == 'resolved' for row in rows) / len(rows) * 100, 1) if rows else 0,
            'average_resolution_hours': round(avg_resolution_hours, 2),
            'decisions': [{'decision': key, 'count': int(value)} for key, value in by_decision.items()],
            'timeline': [{'date': day.strftime('%Y-%m-%d'), 'opened': int(opened_counts.loc[day]), 'resolved': int(resolved_counts.loc[day])} for day in dates],
        })
