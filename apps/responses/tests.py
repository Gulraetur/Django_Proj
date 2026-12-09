from datetime import timedelta

from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.responses.models import Response
from apps.tasks.models import Task
from apps.users.models import ClientProfile, ExecutorProfile, User

TEST_PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']


@override_settings(PASSWORD_HASHERS=TEST_PASSWORD_HASHERS)
class ResponseApiTestCase(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(username='customer', password='pass12345', role='customer')
        ClientProfile.objects.create(user=self.customer)
        self.executor = User.objects.create_user(username='executor', password='pass12345', role='executor')
        ExecutorProfile.objects.create(user=self.executor)
        self.executor2 = User.objects.create_user(username='executor2', password='pass12345', role='executor')
        ExecutorProfile.objects.create(user=self.executor2)
        self.task = Task.objects.create(
            title='Нужен сайт',
            slug='need-site',
            budget='5000.00',
            deadline=timezone.now() + timedelta(days=7),
            client=self.customer,
            status='search',
        )
        self.other_customer = User.objects.create_user(username='other_customer', password='pass12345', role='customer')
        ClientProfile.objects.create(user=self.other_customer)
        self.other_task = Task.objects.create(
            title='Другая задача',
            slug='other-task',
            budget='100.00',
            deadline=timezone.now() + timedelta(days=7),
            client=self.other_customer,
            status='search',
        )

    def respond(self, user=None, task=None, **overrides):
        user = user or self.executor
        task = task or self.task
        self.client.force_authenticate(user=user)
        data = {
            'proposed_price': '4500.00',
            'proposed_deadline': (timezone.now() + timedelta(days=5)).isoformat(),
            'comment': 'Готов взяться',
        }
        data.update(overrides)
        return self.client.post(f'/api/responses/create/{task.id}/', data, format='json')

    def test_executor_can_respond(self):
        response = self.respond()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'pending')
        self.assertEqual(response.data['executor']['id'], self.executor.id)
        self.assertTrue(Response.objects.filter(task=self.task, executor=self.executor).exists())

    def test_response_requires_authentication(self):
        response = self.client.post(f'/api/responses/create/{self.task.id}/', {
            'proposed_price': '4500.00',
            'proposed_deadline': (timezone.now() + timedelta(days=5)).isoformat(),
            'comment': 'Готов',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cannot_respond_to_own_task(self):
        response = self.respond(user=self.customer)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_customer_cannot_respond_to_other_task(self):
        """Заказчик не может откликаться — это действие только для исполнителя."""
        response = self.respond(user=self.customer, task=self.other_task)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Response.objects.filter(executor=self.customer).exists())

    def test_superuser_customer_cannot_respond(self):
        root = User.objects.create_superuser(
            username='root_customer', email='root_customer@example.com',
            password='pass12345', role='customer',
        )
        response = self.respond(user=root)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_executor_cannot_respond_to_own_task(self):
        own_task = Task.objects.create(
            title='Своя задача',
            slug='own-task',
            budget='100.00',
            deadline=timezone.now() + timedelta(days=3),
            client=self.executor,
            status='search',
        )
        response = self.respond(user=self.executor, task=own_task)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cannot_respond_to_draft(self):
        self.task.status = 'draft'
        self.task.save(update_fields=('status',))
        response = self.respond()
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_duplicate_response_is_rejected(self):
        self.assertEqual(self.respond().status_code, status.HTTP_201_CREATED)
        duplicate = self.respond()
        self.assertEqual(duplicate.status_code, status.HTTP_403_FORBIDDEN)

    def test_invalid_price_is_rejected(self):
        response = self.respond(proposed_price='0')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_executor_without_profile_can_respond(self):
        """Исполнитель без профиля может откликнуться — профиль создаётся автоматически."""
        newcomer = User.objects.create_user(username='newcomer', password='pass12345', role='executor')
        response = self.respond(user=newcomer)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(ExecutorProfile.objects.filter(user=newcomer).exists())

    def test_only_client_sees_task_responses(self):
        self.respond()
        self.client.force_authenticate(user=self.executor2)
        forbidden = self.client.get(f'/api/responses/task/{self.task.id}/')
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.customer)
        allowed = self.client.get(f'/api/responses/task/{self.task.id}/')
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(allowed.data), 1)

    def test_my_responses(self):
        self.respond()
        response = self.client.get('/api/responses/my/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['task']['id'], self.task.id)

    def test_client_accepts_response_and_others_are_rejected(self):
        first = self.respond(user=self.executor).data['id']
        second = self.respond(user=self.executor2).data['id']

        self.client.force_authenticate(user=self.customer)
        accepted = self.client.patch(f'/api/responses/{first}/', {'action': 'accept'}, format='json')
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        self.assertEqual(accepted.data['task_status'], 'work')

        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'work')
        self.assertEqual(self.task.executor, self.executor)
        self.assertEqual(Response.objects.get(pk=first).status, 'accepted')
        self.assertEqual(Response.objects.get(pk=second).status, 'rejected')

        # В работе управлять откликами уже нельзя
        again = self.client.patch(f'/api/responses/{second}/', {'action': 'accept'}, format='json')
        self.assertEqual(again.status_code, status.HTTP_400_BAD_REQUEST)

    def test_client_rejects_response(self):
        response_id = self.respond().data['id']
        self.client.force_authenticate(user=self.customer)
        rejected = self.client.patch(f'/api/responses/{response_id}/', {'action': 'reject'}, format='json')
        self.assertEqual(rejected.status_code, status.HTTP_200_OK)
        self.assertEqual(Response.objects.get(pk=response_id).status, 'rejected')
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, 'search')
        self.assertIsNone(self.task.executor)

    def test_non_client_cannot_accept_or_reject(self):
        response_id = self.respond().data['id']
        self.client.force_authenticate(user=self.executor2)
        result = self.client.patch(f'/api/responses/{response_id}/', {'action': 'accept'}, format='json')
        self.assertEqual(result.status_code, status.HTTP_403_FORBIDDEN)

    def test_invalid_action(self):
        response_id = self.respond().data['id']
        self.client.force_authenticate(user=self.customer)
        result = self.client.patch(f'/api/responses/{response_id}/', {'action': 'maybe'}, format='json')
        self.assertEqual(result.status_code, status.HTTP_400_BAD_REQUEST)

    def test_response_to_missing_task(self):
        self.client.force_authenticate(user=self.executor)
        result = self.client.post('/api/responses/create/999999/', {
            'proposed_price': '100.00',
            'proposed_deadline': (timezone.now() + timedelta(days=5)).isoformat(),
            'comment': 'Готов',
        }, format='json')
        self.assertEqual(result.status_code, status.HTTP_404_NOT_FOUND)
