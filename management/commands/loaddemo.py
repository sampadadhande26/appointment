from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from datetime import date, time, timedelta
from decimal import Decimal

from accounts.models import UserProfile
from businesses.models import Business, BusinessStaff, StaffAvailability, BusinessHoliday
from services.models import Service
from appointments.models import Appointment
from queue_management.models import WalkInQueue, QueueCounter


class Command(BaseCommand):
    help = 'Generate demo data for QueueEase'

    def handle(self, *args, **options):
        self.stdout.write('Creating demo data...')
        biz1 = self._create_business(
            'Glow & Style Salon', 'SALON',
            'Premium hair and beauty salon offering haircuts, spa, and facial services.',
            '123 Main Street, Downtown', '+1-555-0101', 'info@glowstyle.com',
            time(9, 0), time(20, 0),
        )
        biz2 = self._create_business(
            'City Health Clinic', 'CLINIC',
            'General health clinic offering consultations and wellness services.',
            '456 Health Ave, Medical District', '+1-555-0202', 'contact@cityhealth.com',
            time(8, 0), time(17, 0),
        )

        cust1 = self._get_or_create_user('customer1', 'Customer One', 'CUSTOMER')
        cust2 = self._get_or_create_user('customer2', 'Customer Two', 'CUSTOMER')
        staff_user1 = self._get_or_create_user('staff1', 'Staff Alice', 'STAFF')
        staff_user2 = self._get_or_create_user('staff2', 'Staff Bob', 'STAFF')

        bs1, _ = BusinessStaff.objects.get_or_create(
            business=biz1, user=staff_user1,
            defaults={'position': 'Senior Stylist', 'employee_id': 'EMP-001', 'is_active': True}
        )
        bs2, _ = BusinessStaff.objects.get_or_create(
            business=biz1, user=staff_user2,
            defaults={'position': 'Junior Stylist', 'employee_id': 'EMP-002', 'is_active': True}
        )
        for staff_obj in [bs1, bs2]:
            for dow in range(0, 5):
                StaffAvailability.objects.get_or_create(
                    staff=staff_obj, day_of_week=dow,
                    defaults={'start_time': time(9, 0), 'end_time': time(17, 0), 'is_available': True}
                )

        self.stdout.write('Businesses, users, and staff created.')

        # Services for biz1
        s_haircut, _ = Service.objects.get_or_create(
            business=biz1, name='Haircut',
            defaults={'price': Decimal('200.00'), 'duration_minutes': 30, 'is_active': True, 'max_bookings_per_slot': 2}
        )
        s_spa, _ = Service.objects.get_or_create(
            business=biz1, name='Hair Spa',
            defaults={'price': Decimal('500.00'), 'duration_minutes': 60, 'is_active': True, 'max_bookings_per_slot': 1}
        )
        s_facial, _ = Service.objects.get_or_create(
            business=biz1, name='Facial',
            defaults={'price': Decimal('800.00'), 'duration_minutes': 45, 'is_active': True, 'max_bookings_per_slot': 1}
        )
        # Services for biz2
        s_consult, _ = Service.objects.get_or_create(
            business=biz2, name='Consultation',
            defaults={'price': Decimal('300.00'), 'duration_minutes': 20, 'is_active': True, 'max_bookings_per_slot': 3}
        )
        bs1.assigned_services.set([s_haircut, s_spa])
        bs2.assigned_services.set([s_haircut])

        # Sample appointments
        today = date.today()
        Appointment.objects.get_or_create(
            booking_reference='QEDEMO000001',
            defaults={
                'customer': cust1.userprofile, 'business': biz1, 'service': s_haircut,
                'staff': bs1, 'appointment_date': today, 'start_time': time(10, 0),
                'end_time': time(10, 30), 'status': 'CONFIRMED', 'customer_notes': 'Demo appointment',
            }
        )
        Appointment.objects.get_or_create(
            booking_reference='QEDEMO000002',
            defaults={
                'customer': cust2.userprofile, 'business': biz1, 'service': s_facial,
                'staff': bs2, 'appointment_date': today, 'start_time': time(11, 0),
                'end_time': time(11, 45), 'status': 'PENDING', 'customer_notes': 'Demo pending',
            }
        )
        Appointment.objects.get_or_create(
            booking_reference='QEDEMO000003',
            defaults={
                'customer': cust1.userprofile, 'business': biz2, 'service': s_consult,
                'staff': None, 'appointment_date': today + timedelta(days=1),
                'start_time': time(14, 0), 'end_time': time(14, 20), 'status': 'CONFIRMED',
                'customer_notes': 'Demo consultation',
            }
        )

        # Walk-in queue
        WalkInQueue.objects.get_or_create(
            token_number='Q001', business=biz1, service=s_haircut,
            defaults={'customer': cust1.userprofile, 'customer_name': 'Customer One',
                      'queue_position': 1, 'status': 'WAITING', 'estimated_waiting_minutes': 30}
        )
        WalkInQueue.objects.get_or_create(
            token_number='Q002', business=biz1, service=s_haircut,
            defaults={'customer': cust2.userprofile, 'customer_name': 'Customer Two',
                      'queue_position': 2, 'status': 'WAITING', 'estimated_waiting_minutes': 60}
        )

        self.stdout.write(self.style.SUCCESS('Demo data created successfully!'))
        self.stdout.write('')
        self.stdout.write('Demo Login Credentials:')
        self.stdout.write('  Business Admin 1: bizowner1 / demo1234')
        self.stdout.write('  Business Admin 2: bizowner2 / demo1234')
        self.stdout.write('  Customer 1: customer1 / demo1234')
        self.stdout.write('  Customer 2: customer2 / demo1234')
        self.stdout.write('  Staff 1: staff1 / demo1234')
        self.stdout.write('  Staff 2: staff2 / demo1234')

    def _create_business(self, name, category, desc, address, phone, email, open_t, close_t):
        biz, _ = Business.objects.get_or_create(
            name=name,
            defaults={
                'description': desc, 'category': category, 'address': address,
                'contact_number': phone, 'email': email,
                'opening_time': open_t, 'closing_time': close_t, 'status': 'ACTIVE',
            }
        )
        first, _, last = name.split(' ', 1) if ' ' in name else (name, '', '')
        owner = self._get_or_create_user(
            'bizowner' + str(Business.objects.count()), first + ' ' + last, 'BUSINESS_ADMIN'
        )
        biz.owner = owner
        biz.save()
        return biz

    def _get_or_create_user(self, username, full_name, role):
        first, _, last = full_name.partition(' ')
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'email': f'{username}@demo.com', 'first_name': first, 'last_name': last}
        )
        if created:
            user.set_password('demo1234')
            user.save()
        profile = user.userprofile
        profile.role = role
        profile.save()
        return user