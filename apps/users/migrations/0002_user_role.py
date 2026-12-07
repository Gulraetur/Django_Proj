from django.db import migrations, models


def assign_existing_roles(apps, schema_editor):
    User = apps.get_model('users', 'User')
    ExecutorProfile = apps.get_model('users', 'ExecutorProfile')
    executor_ids = ExecutorProfile.objects.values_list('user_id', flat=True)
    User.objects.filter(id__in=executor_ids).update(role='executor')


class Migration(migrations.Migration):
    dependencies = [
        ('users', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='role',
            field=models.CharField(
                choices=[('customer', 'Заказчик'), ('executor', 'Исполнитель'), ('moderator', 'Модератор')],
                default='customer', max_length=20, verbose_name='Роль',
            ),
        ),
        migrations.RunPython(assign_existing_roles, migrations.RunPython.noop),
    ]
