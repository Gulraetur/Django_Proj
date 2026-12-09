from django.db import transaction

from .models import Task, TaskHistory


def change_task_status(task, new_status, changed_by, comment=''):
    """Меняет статус задачи и пишет запись в историю."""
    old_status = task.status
    task.status = new_status
    task.save(update_fields=('status', 'updated_at'))
    return TaskHistory.objects.create(
        task=task,
        from_status=old_status,
        to_status=new_status,
        changed_by=changed_by,
        comment=comment,
    )


@transaction.atomic
def assign_executor(task, executor, changed_by):
    """Назначает исполнителя, переводит задачу в работу и обновляет отклики."""
    old_status = task.status
    task.executor = executor
    task.status = 'work'
    task.save(update_fields=('executor', 'status', 'updated_at'))
    TaskHistory.objects.create(
        task=task,
        from_status=old_status,
        to_status='work',
        changed_by=changed_by,
        comment=f'Выбран исполнитель {executor.get_full_name() or executor.username}',
    )
    task.responses.exclude(executor=executor).update(status='rejected')
    task.responses.filter(executor=executor).update(status='accepted')
