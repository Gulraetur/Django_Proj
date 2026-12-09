from django.contrib import admin

from .models import Dispute, Task, TaskHistory, TaskMaterial


class TaskMaterialInline(admin.TabularInline):
    model = TaskMaterial
    extra = 1


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "status", "client", "executor", "budget")
    list_filter = ("status", "category")
    search_fields = ("title", "description")
    prepopulated_fields = {"slug": ("title",)}
    inlines = (TaskMaterialInline,)


@admin.register(TaskHistory)
class TaskHistoryAdmin(admin.ModelAdmin):
    list_display = ('task', 'from_status', 'to_status', 'changed_by', 'created_at')


@admin.register(TaskMaterial)
class TaskMaterialAdmin(admin.ModelAdmin):
    list_display = ('id', 'title')


@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display = ('id', 'task', 'opened_by', 'status', 'decision', 'opened_at')
    list_filter = ('status', 'decision')
