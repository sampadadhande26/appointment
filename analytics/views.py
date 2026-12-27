from datetime import date, timedelta
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Avg
from django.db.models.functions import TruncDay, TruncMonth

from businesses.models import Business, BusinessStaff
from appointments.models import Appointment
from queue_management.models import WalkInQueue
from accounts.models import UserProfile


def _is_business_admin(user):
    return user.is_authenticated and hasattr(user, 'userprofile') and user.userprofile.role == 'BUSINESS_ADMIN'


def _get_owned_business(user):
    return Business.objects.filter(owner=user).first()


@login_required
def admin_dashboard(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')

    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')

    today = date.today()

    total_appointments = Appointment.objects.filter(business=business).count()
    today_appointments = Appointment.objects.filter(business=business, appointment_date=today).count()
    upcoming_appointments = Appointment.objects.filter(business=business, appointment_date__gt=today).count()
    completed_appointments = Appointment.objects.filter(business=business, status='COMPLETED').count()
    cancelled_appointments = Appointment.objects.filter(business=business, status='CANCELLED').count()
    total_customers = UserProfile.objects.filter(role='CUSTOMER', appointments__business=business).distinct().count()
    active_staff = BusinessStaff.objects.filter(business=business, is_active=True).count()
    walk_in_customers = WalkInQueue.objects.filter(business=business).count()

    completed_qs = WalkInQueue.objects.filter(
        business=business, status='COMPLETED', started_at__isnull=False
    )
    wait_minutes = []
    for q in completed_qs:
        if q.started_at and q.created_at:
            delta = (q.started_at - q.created_at).total_seconds() / 60
            wait_minutes.append(delta)
    avg_waiting = round(sum(wait_minutes) / len(wait_minutes), 1) if wait_minutes else 0

    # Chart 1: Daily Appointment Trends (last 7 days)
    seven_days_ago = today - timedelta(days=6)
    daily = (Appointment.objects.filter(business=business, appointment_date__gte=seven_days_ago)
             .annotate(day=TruncDay('appointment_date'))
             .values('day')
             .annotate(count=Count('id'))
             .order_by('day'))
    daily_labels = []
    daily_data = []
    daily_map = {d['day'].date(): d['count'] for d in daily}
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        daily_labels.append(d.strftime('%a'))
        daily_data.append(daily_map.get(d, 0))

    # Chart 2: Monthly Booking Statistics (last 6 months)
    monthly = (Appointment.objects.filter(business=business, appointment_date__gte=today - timedelta(days=180))
               .annotate(month=TruncMonth('appointment_date'))
               .values('month')
               .annotate(count=Count('id'))
               .order_by('month'))
    monthly_labels = []
    monthly_data = []
    monthly_map = {m['month'].date().replace(day=1): m['count'] for m in monthly}
    for i in range(5, -1, -1):
        m = (today.replace(day=1) - timedelta(days=i * 30)).replace(day=1)
        monthly_labels.append(m.strftime('%b %Y'))
        monthly_data.append(monthly_map.get(m, 0))

    # Chart 3: Appointment Status Distribution
    status_dist = (Appointment.objects.filter(business=business)
                   .values('status')
                   .annotate(count=Count('id')))
    status_labels = [dict(Appointment.STATUS_CHOICES).get(s['status'], s['status']) for s in status_dist]
    status_data = [s['count'] for s in status_dist]

    # Chart 4: Popular Services
    popular_services = (Appointment.objects.filter(business=business)
                        .values('service__name')
                        .annotate(count=Count('id'))
                        .order_by('-count')[:5])
    service_labels = [s['service__name'] for s in popular_services]
    service_data = [s['count'] for s in popular_services]

    # Chart 5: Staff Performance
    staff_perf = (Appointment.objects.filter(business=business, staff__isnull=False, status='COMPLETED')
                  .values('staff__user__username')
                  .annotate(count=Count('id'))
                  .order_by('-count')[:5])
    staff_labels = [s['staff__user__username'] for s in staff_perf]
    staff_data = [s['count'] for s in staff_perf]

    recent_bookings = Appointment.objects.filter(business=business).order_by('-created_at')[:10]
    waiting_queue = WalkInQueue.objects.filter(business=business, status='WAITING').order_by('token_number')[:5]
    serving_queue = WalkInQueue.objects.filter(business=business, status='SERVING').order_by('token_number').first()

    context = {
        'business': business,
        'total_appointments': total_appointments,
        'today_appointments': today_appointments,
        'upcoming_appointments': upcoming_appointments,
        'completed_appointments': completed_appointments,
        'cancelled_appointments': cancelled_appointments,
        'total_customers': total_customers,
        'active_staff': active_staff,
        'walk_in_customers': walk_in_customers,
        'avg_waiting': avg_waiting,
        'daily_labels': daily_labels,
        'daily_data': daily_data,
        'monthly_labels': monthly_labels,
        'monthly_data': monthly_data,
        'status_labels': status_labels,
        'status_data': status_data,
        'service_labels': service_labels,
        'service_data': service_data,
        'staff_labels': staff_labels,
        'staff_data': staff_data,
        'recent_bookings': recent_bookings,
        'waiting_queue': waiting_queue,
        'serving_queue': serving_queue,
    }
    return render(request, 'analytics/dashboard.html', context)