from django.urls import path
from .views import (
    AcceptTaskView, CancelTaskView, DeliverTaskView, PublishTaskView, RevisionTaskView,
    TaskDetailView, TaskListCreateView, TaskMaterialsView,
)
from .moderation import DisputeListView, DisputeReportView, OpenDisputeView, ResolveDisputeView

urlpatterns = [
    path('', TaskListCreateView.as_view(), name='task-list'),
    path('<int:pk>/', TaskDetailView.as_view(), name='task-detail'),
    path('<int:task_id>/deliver/', DeliverTaskView.as_view(), name='deliver'),
    path('<int:task_id>/accept/', AcceptTaskView.as_view(), name='accept'),
    path('<int:task_id>/revision/', RevisionTaskView.as_view(), name='revision'),
    path('<int:task_id>/materials/', TaskMaterialsView.as_view(), name='materials'),
    path('<int:task_id>/publish/', PublishTaskView.as_view(), name='publish'),
    path('<int:task_id>/cancel/', CancelTaskView.as_view(), name='cancel'),
    path('<int:task_id>/dispute/', OpenDisputeView.as_view(), name='open-dispute'),
    path('moderation/disputes/', DisputeListView.as_view(), name='moderation-disputes'),
    path('moderation/disputes/<int:dispute_id>/resolve/', ResolveDisputeView.as_view(), name='resolve-dispute'),
    path('moderation/report/', DisputeReportView.as_view(), name='dispute-report'),
]
