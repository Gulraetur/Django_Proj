from datetime import timedelta

from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.responses.models import Response
from apps.tasks.models import Dispute, Task, TaskHistory
from apps.users.models import ClientProfile, ExecutorProfile, User

TEST_PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']


@override_settings(PASSWORD_HASHERS=TEST_PASSWORD_HASHERS)
class TaskApiTestCase(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(username='customer', password='pass12345', role='customer')
        ClientProfile.objects.create(user=self.customer)
        self.executor = User.objects.create_user(username='executor', password='pass12345', role='executor')
        ExecutorProfile.objects.create(user=self.executor)
        self.other = User.objects.create_user(username='other', password='pass12345', role='customer')
        ClientProfile.objects.create(user=self.other)
        self.moderator = User.objects.create_user(username='moderator', password='pass12345', role='moderator')

    def make_task(self, **kwargs):
        data = {
            'title': 'Тестовая задача',
            'slug': f'task-{Task.objects.count() + 1}',
            'budget': '1000.00',
            'deadline': timezone.now() + timedelta(days=3),
            'client': self.customer,
            'status': 'search',
        }
        data.update(kwargs)
        return Task.objects.create(**data)

    def as_user(self, user):
        self.client.force_authenticate(user=user)


class TaskVisibilityTests(TaskApiTestCase):
    def test_published_task_detail_available_for_executor(self):
        task = self.make_task()
        self.as_user(self.executor)
        response = self.client.get(f'/api/tasks/{task.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], task.id)

    def test_published_task_detail_available_for_any_authenticated_user(self):
        task = self.make_task()
        self.as_user(self.other)
        response = self.client.get(f'/api/tasks/{task.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_draft_is_visible_only_to_owner_and_moderator(self):
        task = self.make_task(status='draft')
        self.as_user(self.customer)
        self.assertEqual(self.client.get(f'/api/tasks/{task.id}/').status_code, status.HTTP_200_OK)

        self.as_user(self.executor)
        self.assertEqual(self.client.get(f'/api/tasks/{task.id}/').status_code, status.HTTP_404_NOT_FOUND)

        self.as_user(self.moderator)
        self.assertEqual(self.client.get(f'/api/tasks/{task.id}/').status_code, status.HTTP_200_OK)

    def test_draft_hidden_from_default_list(self):
        self.make_task(status='draft')
        self.make_task(status='search')
        self.as_user(self.executor)
        response = self.client.get('/api/tasks/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        statuses = [item['status'] for item in response.data]
        self.assertNotIn('draft', statuses)

    def test_anonymous_cannot_view_tasks(self):
        task = self.make_task()
        response = self.client.get(f'/api/tasks/{task.id}/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_catalog_shows_only_search_tasks(self):
        search_task = self.make_task(status='search')
        work_task = self.make_task(status='work', executor=self.executor)
        closed_task = self.make_task(status='closed', executor=self.executor)
        cancelled_task = self.make_task(status='cancelled')
        draft_task = self.make_task(status='draft')

        self.as_user(self.other)
        response = self.client.get('/api/tasks/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = {item['id'] for item in response.data}
        self.assertIn(search_task.id, ids)
        self.assertNotIn(work_task.id, ids)
        self.assertNotIn(closed_task.id, ids)
        self.assertNotIn(cancelled_task.id, ids)
        self.assertNotIn(draft_task.id, ids)

    def test_catalog_status_filter_cannot_expose_hidden_tasks(self):
        work_task = self.make_task(status='work', executor=self.executor)
        self.as_user(self.other)
        response = self.client.get('/api/tasks/?status=work')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn(work_task.id, {item['id'] for item in response.data})

    def test_executor_feed_contains_only_search_tasks(self):
        search_task = self.make_task(status='search')
        work_task = self.make_task(status='work', executor=self.executor)
        self.as_user(self.other)
        response = self.client.get('/api/tasks/?role=executor')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = {item['id'] for item in response.data}
        self.assertIn(search_task.id, ids)
        self.assertNotIn(work_task.id, ids)

    def test_work_and_closed_tasks_are_hidden_from_non_participants(self):
        work_task = self.make_task(status='work', executor=self.executor)
        closed_task = self.make_task(status='closed', executor=self.executor)

        self.as_user(self.other)
        self.assertEqual(
            self.client.get(f'/api/tasks/{work_task.id}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(f'/api/tasks/{closed_task.id}/').status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.as_user(self.customer)
        self.assertEqual(
            self.client.get(f'/api/tasks/{work_task.id}/').status_code,
            status.HTTP_200_OK,
        )
        self.as_user(self.executor)
        self.assertEqual(
            self.client.get(f'/api/tasks/{closed_task.id}/').status_code,
            status.HTTP_200_OK,
        )

    def test_profile_lists_show_own_tasks_of_any_status(self):
        work_task = self.make_task(status='work', executor=self.executor)
        closed_task = self.make_task(status='closed', executor=self.executor)
        draft_task = self.make_task(status='draft')

        self.as_user(self.customer)
        customer_list = self.client.get('/api/tasks/?role=customer')
        customer_ids = {item['id'] for item in customer_list.data}
        self.assertTrue({work_task.id, closed_task.id, draft_task.id} <= customer_ids)

        self.as_user(self.executor)
        executor_list = self.client.get('/api/tasks/?role=executor_my')
        executor_ids = {item['id'] for item in executor_list.data}
        self.assertEqual({work_task.id, closed_task.id}, executor_ids)

    def test_materials_are_hidden_from_non_participants(self):
        task = self.make_task(status='work', executor=self.executor)
        self.as_user(self.other)
        response = self.client.get(f'/api/tasks/{task.id}/materials/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.as_user(self.customer)
        response = self.client.get(f'/api/tasks/{task.id}/materials/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class TaskLifecycleTests(TaskApiTestCase):
    def test_customer_can_create_and_publish_task(self):
        """Заказчик создаёт задачу и переводит её из черновика в поиск."""
        self.as_user(self.customer)
        response = self.client.post('/api/tasks/', {
            'title': 'Задача от заказчика',
            'budget': '1500.00',
            'deadline': (timezone.now() + timedelta(days=5)).isoformat(),
            'description': 'Описание',
            'category': 'IT',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'draft')
        self.assertEqual(response.data['client']['id'], self.customer.id)
        self.assertTrue(ClientProfile.objects.filter(user=self.customer).exists())
        task_id = response.data['id']

        publish = self.client.post(f'/api/tasks/{task_id}/publish/')
        self.assertEqual(publish.status_code, status.HTTP_200_OK)
        self.assertEqual(Task.objects.get(pk=task_id).status, 'search')

        my_tasks = self.client.get('/api/tasks/?role=customer')
        self.assertEqual(my_tasks.status_code, status.HTTP_200_OK)
        self.assertIn(task_id, [item['id'] for item in my_tasks.data])

    def test_executor_cannot_create_task(self):
        self.as_user(self.executor)
        response = self.client.post('/api/tasks/', {
            'title': 'Задача от исполнителя',
            'budget': '1500.00',
            'deadline': (timezone.now() + timedelta(days=5)).isoformat(),
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Task.objects.filter(title='Задача от исполнителя').exists())

    def test_superuser_executor_cannot_create_task(self):
        """Роль важнее флага суперпользователя: создавать задачи может только заказчик."""
        root = User.objects.create_superuser(
            username='root', email='root@example.com', password='pass12345', role='executor',
        )
        self.as_user(root)
        response = self.client.post('/api/tasks/', {
            'title': 'Задача от суперпользователя-исполнителя',
            'budget': '1500.00',
            'deadline': (timezone.now() + timedelta(days=5)).isoformat(),
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_publish_requires_owner(self):
        task = self.make_task(status='draft')
        self.as_user(self.other)
        response = self.client.post(f'/api/tasks/{task.id}/publish/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_publish_non_draft_is_rejected(self):
        task = self.make_task(status='search')
        self.as_user(self.customer)
        response = self.client.post(f'/api/tasks/{task.id}/publish/')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_status_cannot_be_changed_through_update(self):
        task = self.make_task(status='search')
        self.as_user(self.customer)
        response = self.client.patch(f'/api/tasks/{task.id}/', {
            'status': 'closed',
            'title': 'Обновлённое название',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        task.refresh_from_db()
        self.assertEqual(task.status, 'search')
        self.assertEqual(task.title, 'Обновлённое название')

    def test_other_user_cannot_edit_task(self):
        task = self.make_task(status='search')
        self.as_user(self.other)
        response = self.client.patch(f'/api/tasks/{task.id}/', {'title': 'Взлом'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_full_task_lifecycle(self):
        task = self.make_task()

        # Исполнитель откликается
        self.as_user(self.executor)
        response = self.client.post(f'/api/responses/create/{task.id}/', {
            'proposed_price': '900.00',
            'proposed_deadline': (timezone.now() + timedelta(days=2)).isoformat(),
            'comment': 'Сделаю быстро',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        response_id = response.data['id']

        task_detail = self.client.get(f'/api/tasks/{task.id}/')
        self.assertEqual(task_detail.data['my_response']['status'], 'pending')

        # Заказчик назначает исполнителя
        self.as_user(self.customer)
        accepted = self.client.patch(f'/api/responses/{response_id}/', {'action': 'accept'}, format='json')
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        task.refresh_from_db()
        self.assertEqual(task.status, 'work')
        self.assertEqual(task.executor, self.executor)
        self.assertEqual(Response.objects.get(pk=response_id).status, 'accepted')

        # Исполнитель сдаёт результат
        self.as_user(self.executor)
        delivered = self.client.post(f'/api/tasks/{task.id}/deliver/', {
            'title': 'Результат',
            'url': 'https://example.com/result',
        }, format='json')
        self.assertEqual(delivered.status_code, status.HTTP_201_CREATED)
        task.refresh_from_db()
        self.assertEqual(task.status, 'review')

        # Заказчик отправляет на доработку
        self.as_user(self.customer)
        revision = self.client.post(f'/api/tasks/{task.id}/revision/', {'comment': 'Поправьте отступы'}, format='json')
        self.assertEqual(revision.status_code, status.HTTP_200_OK)
        task.refresh_from_db()
        self.assertEqual(task.status, 'work')

        # Исполнитель сдаёт повторно, заказчик принимает
        self.as_user(self.executor)
        self.client.post(f'/api/tasks/{task.id}/deliver/', {
            'title': 'Результат 2',
            'url': 'https://example.com/result-2',
        }, format='json')
        self.as_user(self.customer)
        closed = self.client.post(f'/api/tasks/{task.id}/accept/')
        self.assertEqual(closed.status_code, status.HTTP_200_OK)
        task.refresh_from_db()
        self.assertEqual(task.status, 'closed')

        transitions = list(
            TaskHistory.objects.filter(task=task).order_by('id').values_list('to_status', flat=True)
        )
        self.assertEqual(transitions, ['work', 'review', 'work', 'review', 'closed'])
        self.assertIn('Поправьте отступы', TaskHistory.objects.filter(task=task, to_status='work').last().comment)

    def test_deliver_forbidden_for_non_executor(self):
        task = self.make_task(status='work', executor=self.executor)
        self.as_user(self.other)
        response = self.client.post(f'/api/tasks/{task.id}/deliver/', {
            'title': 'Результат', 'url': 'https://example.com/x',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_accept_forbidden_for_non_client(self):
        task = self.make_task(status='review', executor=self.executor)
        self.as_user(self.executor)
        response = self.client.post(f'/api/tasks/{task.id}/accept/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_accept_requires_review_status(self):
        task = self.make_task(status='work', executor=self.executor)
        self.as_user(self.customer)
        response = self.client.post(f'/api/tasks/{task.id}/accept/')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_forbidden_for_started_task(self):
        task = self.make_task(status='work', executor=self.executor)
        self.as_user(self.customer)
        response = self.client.delete(f'/api/tasks/{task.id}/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_customer_can_cancel_search_task(self):
        task = self.make_task(status='search')
        self.as_user(self.customer)
        response = self.client.post(f'/api/tasks/{task.id}/cancel/', {'comment': 'Передумал'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        task.refresh_from_db()
        self.assertEqual(task.status, 'cancelled')
        self.assertTrue(TaskHistory.objects.filter(task=task, to_status='cancelled').exists())

    def test_executor_cannot_cancel_task(self):
        task = self.make_task(status='search')
        self.as_user(self.executor)
        response = self.client.post(f'/api/tasks/{task.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cannot_cancel_task_in_work(self):
        task = self.make_task(status='work', executor=self.executor)
        self.as_user(self.customer)
        response = self.client.post(f'/api/tasks/{task.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_owner_can_delete_draft(self):
        task = self.make_task(status='draft')
        self.as_user(self.customer)
        response = self.client.delete(f'/api/tasks/{task.id}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Task.objects.filter(pk=task.id).exists())


class DisputeTests(TaskApiTestCase):
    def make_dispute(self, task, reason='Не устроил результат'):
        self.as_user(self.customer)
        return self.client.post(f'/api/tasks/{task.id}/dispute/', {'reason': reason}, format='json')

    def test_client_can_open_dispute(self):
        task = self.make_task(status='work', executor=self.executor)
        response = self.make_dispute(task)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        task.refresh_from_db()
        self.assertEqual(task.status, 'dispute')
        dispute = Dispute.objects.get(pk=response.data['id'])
        self.assertEqual(dispute.opened_by, self.customer)
        self.assertEqual(dispute.status, 'open')
        self.assertTrue(TaskHistory.objects.filter(task=task, to_status='dispute').exists())

    def test_executor_can_open_dispute(self):
        task = self.make_task(status='review', executor=self.executor)
        self.as_user(self.executor)
        response = self.client.post(f'/api/tasks/{task.id}/dispute/', {'reason': 'Заказчик не принимает'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Dispute.objects.get(pk=response.data['id']).opened_by, self.executor)

    def test_non_participant_cannot_open_dispute(self):
        task = self.make_task(status='work', executor=self.executor)
        self.as_user(self.other)
        response = self.client.post(f'/api/tasks/{task.id}/dispute/', {'reason': 'Хочу вмешаться'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_dispute_requires_reason(self):
        task = self.make_task(status='work', executor=self.executor)
        self.as_user(self.customer)
        response = self.client.post(f'/api/tasks/{task.id}/dispute/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_dispute_cannot_be_opened_for_draft_or_search(self):
        task = self.make_task(status='search')
        response = self.make_dispute(task)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_only_one_open_dispute(self):
        task = self.make_task(status='work', executor=self.executor)
        self.assertEqual(self.make_dispute(task).status_code, status.HTTP_201_CREATED)
        response = self.client.post(f'/api/tasks/{task.id}/dispute/', {'reason': 'Ещё раз'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_moderator_resolves_dispute(self):
        task = self.make_task(status='work', executor=self.executor)
        dispute_id = self.make_dispute(task).data['id']

        self.as_user(self.moderator)
        listed = self.client.get('/api/tasks/moderation/disputes/?status=open')
        self.assertEqual(listed.status_code, status.HTTP_200_OK)
        self.assertEqual([item['id'] for item in listed.data], [dispute_id])

        resolved = self.client.post(
            f'/api/tasks/moderation/disputes/{dispute_id}/resolve/',
            {'decision': 'return_to_work', 'resolution': 'Вернуть в работу'},
            format='json',
        )
        self.assertEqual(resolved.status_code, status.HTTP_200_OK)
        task.refresh_from_db()
        self.assertEqual(task.status, 'work')
        dispute = Dispute.objects.get(pk=dispute_id)
        self.assertEqual(dispute.status, 'resolved')
        self.assertEqual(dispute.decision, 'return_to_work')
        self.assertEqual(dispute.resolved_by, self.moderator)

        # Второй раз решить тот же спор нельзя
        again = self.client.post(
            f'/api/tasks/moderation/disputes/{dispute_id}/resolve/',
            {'decision': 'complete_task', 'resolution': 'Ещё раз'},
            format='json',
        )
        self.assertEqual(again.status_code, status.HTTP_409_CONFLICT)

    def test_dispute_can_be_opened_again_after_resolution(self):
        task = self.make_task(status='work', executor=self.executor)
        first_id = self.make_dispute(task).data['id']
        self.as_user(self.moderator)
        self.client.post(
            f'/api/tasks/moderation/disputes/{first_id}/resolve/',
            {'decision': 'return_to_work', 'resolution': 'В работу'},
            format='json',
        )
        self.as_user(self.executor)
        second = self.client.post(f'/api/tasks/{task.id}/dispute/', {'reason': 'Повторно'}, format='json')
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Dispute.objects.filter(task=task).count(), 2)

    def test_non_moderator_cannot_resolve_or_list(self):
        task = self.make_task(status='work', executor=self.executor)
        dispute_id = self.make_dispute(task).data['id']
        self.as_user(self.customer)
        self.assertEqual(
            self.client.get('/api/tasks/moderation/disputes/').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        response = self.client.post(
            f'/api/tasks/moderation/disputes/{dispute_id}/resolve/',
            {'decision': 'complete_task', 'resolution': 'Сам решу'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_moderator_report(self):
        task = self.make_task(status='work', executor=self.executor)
        self.make_dispute(task)
        self.as_user(self.moderator)
        response = self.client.get('/api/tasks/moderation/report/?days=30')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['total'], 1)
        self.assertEqual(response.data['open'], 1)

    def test_task_detail_exposes_disputes(self):
        task = self.make_task(status='work', executor=self.executor)
        self.make_dispute(task, reason='Причина спора')
        detail = self.client.get(f'/api/tasks/{task.id}/')
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(len(detail.data['disputes']), 1)
        self.assertEqual(detail.data['disputes'][0]['reason'], 'Причина спора')
