from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('tasks', '0010_task_category'),
    ]

    operations = [
        migrations.AlterField(
            model_name='task',
            name='status',
            field=models.CharField(
                choices=[
                    ('draft', 'Черновик'), ('search', 'Поиск исполнителя'), ('work', 'В работе'),
                    ('delivered', 'Сдача результата'), ('review', 'Приём'), ('closed', 'Закрыт'),
                    ('dispute', 'Оспаривание'), ('cancelled', 'Отменён'),
                ], default='draft', max_length=20, verbose_name='Статус',
            ),
        ),
        migrations.CreateModel(
            name='Dispute',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reason', models.TextField(verbose_name='Причина спора')),
                ('status', models.CharField(choices=[('open', 'Открыт'), ('resolved', 'Решён')], db_index=True, default='open', max_length=20)),
                ('decision', models.CharField(blank=True, choices=[('complete_task', 'Завершить задачу'), ('return_to_work', 'Вернуть в работу'), ('cancel_task', 'Отменить задачу')], max_length=30)),
                ('resolution', models.TextField(blank=True, verbose_name='Комментарий модератора')),
                ('opened_at', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('resolved_at', models.DateTimeField(blank=True, null=True)),
                ('opened_by', models.ForeignKey(null=True, on_delete=models.SET_NULL, related_name='opened_disputes', to='users.user')),
                ('resolved_by', models.ForeignKey(blank=True, null=True, on_delete=models.SET_NULL, related_name='resolved_disputes', to='users.user')),
                ('task', models.OneToOneField(on_delete=models.CASCADE, related_name='dispute', to='tasks.task', verbose_name='Задача')),
            ],
            options={'verbose_name': 'Спор', 'verbose_name_plural': 'Споры', 'ordering': ('-opened_at',)},
        ),
    ]
