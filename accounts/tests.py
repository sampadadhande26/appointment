from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from accounts.models import UserProfile


class UserRegistrationTest(TestCase):
    def test_user_registration(self):
        response = self.client.post(reverse('accounts:register'), {
            'username': 'testuser',
            'email': 'test@example.com',
            'password1': 'demo1234',
            'password2': 'demo1234',
            'role': 'CUSTOMER',
            'first_name': 'Test',
            'last_name': 'User',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username='testuser').exists())
        user = User.objects.get(username='testuser')
        self.assertEqual(user.userprofile.role, 'CUSTOMER')

    def test_duplicate_username(self):
        User.objects.create_user(username='dupuser', password='demo1234')
        response = self.client.post(reverse('accounts:register'), {
            'username': 'dupuser',
            'email': 'dup@example.com',
            'password1': 'demo1234',
            'password2': 'demo1234',
            'role': 'CUSTOMER',
        })
        self.assertEqual(response.status_code, 200)


class UserLoginLogoutTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='loginuser', password='demo1234')
        self.user.userprofile.role = 'CUSTOMER'
        self.user.userprofile.save()

    def test_login(self):
        response = self.client.post(reverse('accounts:login'), {
            'username': 'loginuser',
            'password': 'demo1234',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.client.session.get('_auth_user_id'))

    def test_logout(self):
        self.client.login(username='loginuser', password='demo1234')
        response = self.client.get(reverse('accounts:logout'))
        self.assertEqual(response.status_code, 302)
        self.assertFalse('_auth_user_id' in self.client.session)


class RolePermissionTest(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(username='cust', password='demo1234')
        self.customer.userprofile.role = 'CUSTOMER'
        self.customer.userprofile.save()
        self.admin = User.objects.create_user(username='bizadmin', password='demo1234')
        self.admin.userprofile.role = 'BUSINESS_ADMIN'
        self.admin.userprofile.save()

    def test_customer_cannot_access_admin_views(self):
        self.client.login(username='cust', password='demo1234')
        response = self.client.get(reverse('analytics:dashboard'))
        self.assertEqual(response.status_code, 302)  # redirect

    def test_admin_access_denied_without_business(self):
        self.client.login(username='bizadmin', password='demo1234')
        response = self.client.get(reverse('analytics:dashboard'))
        self.assertEqual(response.status_code, 302)  # redirect to create business