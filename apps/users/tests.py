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
class UserApiTestCase(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(username='customer', password='pass12345', role='customer')
        ClientProfile.objects.create(user=self.customer)
        self.executor = User.objects.create_user(
            username='executor', password='pass12345', role='executor',
            first_name='Иван', last_name='Петров',
        )
        profile = ExecutorProfile.objects.create(user=self.executor, bio='Пишу сайты на Django')
        self.task = Task.objects.create(
            title='Сайт',
            slug='site',
            budget='3000.00',
            deadline=timezone.now() + timedelta(days=4),
            client=self.customer,
            executor=self.executor,
            status='closed',
        )
        Response.objects.create(
            task=self.task,
            executor=self.executor,
            proposed_price='3000.00',
            proposed_deadline=timezone.now() + timedelta(days=4),
            comment='Сделаю',
            status='accepted',
        )

    def test_register_customer_creates_client_profile(self):
        response = self.client.post('/api/users/register/', {
            'username': 'newcustomer',
            'email': 'new@example.com',
            'password': 'strongpass123',
            'role': 'customer',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username='newcustomer')
        self.assertTrue(ClientProfile.objects.filter(user=user).exists())
        self.assertFalse(ExecutorProfile.objects.filter(user=user).exists())

    def test_register_executor_creates_executor_profile(self):
        response = self.client.post('/api/users/register/', {
            'username': 'newexecutor',
            'email': 'executor@example.com',
            'password': 'strongpass123',
            'role': 'executor',
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username='newexecutor')
        self.assertTrue(ExecutorProfile.objects.filter(user=user).exists())
        self.assertFalse(ClientProfile.objects.filter(user=user).exists())

    def test_profile_returns_current_user(self):
        self.client.force_authenticate(user=self.executor)
        response = self.client.get('/api/users/profile/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], 'executor')
        self.assertEqual(response.data['full_name'], 'Иван Петров')

    def test_public_profile_requires_authentication(self):
        response = self.client.get(f'/api/users/{self.executor.id}/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_public_profile_shows_executor_information_and_stats(self):
        self.client.force_authenticate(user=self.customer)
        response = self.client.get(f'/api/users/{self.executor.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], 'executor')
        self.assertEqual(response.data['full_name'], 'Иван Петров')
        self.assertEqual(response.data['bio'], 'Пишу сайты на Django')
        self.assertTrue(response.data['is_executor'])
        self.assertFalse(response.data['is_customer'])
        self.assertEqual(response.data['stats']['tasks_completed'], 1)
        self.assertEqual(response.data['stats']['responses_count'], 1)

    def test_public_profile_404_for_missing_user(self):
        self.client.force_authenticate(user=self.customer)
        response = self.client.get('/api/users/999999/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
