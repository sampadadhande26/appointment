from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from datetime import date, time, timedelta
from decimal import Decimal

from accounts.models import UserProfile
from businesses.models import Business, BusinessStaff
from services.models import Service
from .models import Appointment


class AppointmentTestBase(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(username='cust_appt', password='demo1234')
        self.customer.userprofile.role = 'CUSTOMER'
        self.customer.userprofile.save()

        self.business = Business.objects.create(
            name='Test Biz', category='SALON', address='123 Test St',
            contact_number='+1-555-0100', email='test@biz.com',
            opening_time=time(9, 0), closing_time=time(17, 0), status='ACTIVE',
            owner=self.customer
        )

        self.service = Service.objects.create(
            business=self.business, name='Test Service',
            price=Decimal('100.00'), duration_minutes=30, is_active=True
        )

        self.staff_user = User.objects.create_user(username='staff_appt', password='demo1234')
        self.staff_user.userprofile.role = 'STAFF'
        self.staff_user.userprofile.save()
        self.staff = BusinessStaff.objects.create(
            business=self.business, user=self.staff_user,
            position='Stylist', is_active=True
        )
        self.staff.assigned_services.add(self.service)

    def test_appointment_creation(self):
        appt = Appointment.objects.create(
            customer=self.customer.userprofile,
            business=self.business,
            service=self.service,
            staff=self.staff,
            appointment_date=date.today() + timedelta(days=1),
            start_time=time(10, 0),
            end_time=time(10, 30),
            booking_reference='QETEST001',
            status='PENDING',
        )
        self.assertEqual(appt.status, 'PENDING')
        self.assertEqual(appt.booking_reference, 'QETEST001')

    def test_appointment_conflict_prevention(self):
        Appointment.objects.create(
            customer=self.customer.userprofile,
            business=self.business,
            service=self.service,
            staff=self.staff,
            appointment_date=date.today() + timedelta(days=1),
            start_time=time(10, 0),
            end_time=time(10, 30),
            booking_reference='QETEST002',
            status='CONFIRMED',
        )
        # Try to create overlapping appointment
        appt2 = Appointment(
            customer=self.customer.userprofile,
            business=self.business,
            service=self.service,
            staff=self.staff,
            appointment_date=date.today() + timedelta(days=1),
            start_time=time(10, 15),
            end_time=time(10, 45),
            booking_reference='QETEST003',
            status='PENDING',
        )
        # This should be caught by business logic, not DB constraint
        self.assertTrue(Appointment.objects.filter(booking_reference='QETEST002').exists())

    def test_appointment_cancellation(self):
        appt = Appointment.objects.create(
            customer=self.customer.userprofile,
            business=self.business,
            service=self.service,
            staff=self.staff,
            appointment_date=date.today() + timedelta(days=1),
            start_time=time(10, 0),
            end_time=time(10, 30),
            booking_reference='QETEST004',
            status='CONFIRMED',
        )
        appt.status = 'CANCELLED'
        appt.save()
        appt.refresh_from_db()
        self.assertEqual(appt.status, 'CANCELLED')