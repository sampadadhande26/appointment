from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from datetime import time
from decimal import Decimal

from .models import Business, BusinessStaff
from services.models import Service
from services.models import Service


class BusinessTest(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='biz_owner', password='demo1234')
        self.owner.userprofile.role = 'BUSINESS_ADMIN'
        self.owner.userprofile.save()

    def test_business_creation(self):
        business = Business.objects.create(
            name='Test Business', category='SALON', address='123 Test St',
            contact_number='+1-555-0100', email='test@biz.com',
            opening_time=time(9, 0), closing_time=time(17, 0), status='ACTIVE',
            owner=self.owner
        )
        self.assertEqual(business.name, 'Test Business')
        self.assertEqual(business.owner, self.owner)

    def test_service_creation(self):
        business = Business.objects.create(
            name='Service Biz', category='SALON', address='123 Svc St',
            contact_number='+1-555-0100', email='svc@biz.com',
            opening_time=time(9, 0), closing_time=time(17, 0), status='ACTIVE',
            owner=self.owner
        )
        service = Service.objects.create(
            business=business, name='Test Service', price=Decimal('100.00'),
            duration_minutes=30, is_active=True
        )
        self.assertEqual(service.business, business)
        self.assertEqual(service.price, Decimal('100.00'))

    def test_staff_assignment(self):
        business = Business.objects.create(
            name='Staff Biz', category='SALON', address='123 Staff St',
            contact_number='+1-555-0100', email='staff@biz.com',
            opening_time=time(9, 0), closing_time=time(17, 0), status='ACTIVE',
            owner=self.owner
        )
        staff_user = User.objects.create_user(username='biz_staff', password='demo1234')
        staff_user.userprofile.role = 'STAFF'
        staff_user.userprofile.save()
        staff = BusinessStaff.objects.create(
            business=business, user=staff_user,
            position='Stylist', employee_id='EMP-01', is_active=True
        )
        self.assertEqual(staff.business, business)
        self.assertTrue(staff.is_active)

    def test_business_data_isolation(self):
        biz1 = Business.objects.create(
            name='Biz One', category='SALON', address='1 Iso St',
            contact_number='+1-555-0100', email='iso1@biz.com',
            opening_time=time(9, 0), closing_time=time(17, 0), status='ACTIVE',
            owner=self.owner
        )
        biz2 = Business.objects.create(
            name='Biz Two', category='CLINIC', address='2 Iso St',
            contact_number='+1-555-0200', email='iso2@biz.com',
            opening_time=time(8, 0), closing_time=time(16, 0), status='ACTIVE',
            owner=self.owner
        )
        self.assertNotEqual(biz1.pk, biz2.pk)
        self.assertEqual(biz1.owner, biz2.owner)  # Same owner, different businesses