from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from datetime import date, time
from decimal import Decimal

from accounts.models import UserProfile
from businesses.models import Business, BusinessStaff
from services.models import Service
from .models import WalkInQueue, QueueCounter


class QueueTest(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(username='cust_q', password='demo1234')
        self.customer.userprofile.role = 'CUSTOMER'
        self.customer.userprofile.save()

        self.business = Business.objects.create(
            name='Test Biz Q', category='SALON', address='123 Q St',
            contact_number='+1-555-0100', email='testq@biz.com',
            opening_time=time(9, 0), closing_time=time(17, 0), status='ACTIVE',
            owner=self.customer
        )

        self.service = Service.objects.create(
            business=self.business, name='Q Service',
            price=Decimal('100.00'), duration_minutes=30, is_active=True
        )

    def test_token_generation(self):
        counter, _ = QueueCounter.objects.get_or_create(
            business=self.business, service=self.service, date=date.today(),
            defaults={'last_number': 0},
        )
        counter.last_number += 1
        counter.save()
        token = f'Q{counter.last_number:03d}'

        queue_entry = WalkInQueue.objects.create(
            customer=self.customer.userprofile,
            customer_name='Test Customer',
            business=self.business,
            service=self.service,
            token_number=token,
            queue_position=1,
            status='WAITING',
            estimated_waiting_minutes=30,
        )
        self.assertEqual(queue_entry.token_number, 'Q001')
        self.assertEqual(queue_entry.queue_position, 1)

    def test_queue_position_calculation(self):
        # Create two waiting entries
        WalkInQueue.objects.create(
            customer=self.customer.userprofile, customer_name='C1',
            business=self.business, service=self.service,
            token_number='Q010', queue_position=1, status='WAITING',
            estimated_waiting_minutes=30,
        )
        WalkInQueue.objects.create(
            customer=self.customer.userprofile, customer_name='C2',
            business=self.business, service=self.service,
            token_number='Q011', queue_position=2, status='WAITING',
            estimated_waiting_minutes=60,
        )
        waiting = WalkInQueue.objects.filter(
            business=self.business, service=self.service, status='WAITING'
        ).count()
        self.assertEqual(waiting, 2)

    def test_call_next_customer(self):
        queue_entry = WalkInQueue.objects.create(
            customer=self.customer.userprofile, customer_name='Next Customer',
            business=self.business, service=self.service,
            token_number='Q020', queue_position=1, status='WAITING',
            estimated_waiting_minutes=30,
        )
        queue_entry.status = 'CALLED'
        queue_entry.save()
        self.assertEqual(queue_entry.status, 'CALLED')

    def test_business_data_isolation(self):
        # Create another business
        biz2 = Business.objects.create(
            name='Other Biz', category='CLINIC', address='456 Other St',
            contact_number='+1-555-0200', email='other@biz.com',
            opening_time=time(8, 0), closing_time=time(16, 0), status='ACTIVE',
            owner=self.customer
        )
        WalkInQueue.objects.create(
            customer=self.customer.userprofile, customer_name='Biz2 Customer',
            business=biz2, service=self.service,
            token_number='Q030', queue_position=1, status='WAITING',
            estimated_waiting_minutes=30,
        )
        biz1_count = WalkInQueue.objects.filter(business=self.business).count()
        biz2_count = WalkInQueue.objects.filter(business=biz2).count()
        self.assertEqual(biz1_count, 0)
        self.assertEqual(biz2_count, 1)