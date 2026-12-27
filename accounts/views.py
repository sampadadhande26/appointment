from datetime import date, datetime
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import UserProfile
from appointments.models import Appointment
from queue_management.models import WalkInQueue


def home(request):
    return render(request, 'landing/index.html')


def dashboard_redirect(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    role = getattr(request.user.userprofile, 'role', 'CUSTOMER')
    if role == 'BUSINESS_ADMIN':
        return redirect('analytics:dashboard')
    if role == 'STAFF':
        return redirect('staff_dashboard')
    return redirect('customer_dashboard')


def login_view(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard_redirect')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.first_name or user.username}!')
            return redirect('core:dashboard_redirect')
        else:
            messages.error(request, 'Invalid username or password.')
    return render(request, 'accounts/login.html')


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('accounts:login')


def register(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard_redirect')
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')
        role = request.POST.get('role', 'CUSTOMER')
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()

        errors = []
        if not username:
            errors.append('Username is required.')
        if User.objects.filter(username=username).exists():
            errors.append('Username already taken.')
        if email and User.objects.filter(email=email).exists():
            errors.append('Email already registered.')
        if password1 != password2:
            errors.append('Passwords do not match.')
        if len(password1) < 8:
            errors.append('Password must be at least 8 characters.')
        if role not in dict(UserProfile.ROLE_CHOICES):
            role = 'CUSTOMER'

        if errors:
            for e in errors:
                messages.error(request, e)
            return render(request, 'accounts/register.html', {
                'username': username, 'email': email,
                'first_name': first_name, 'last_name': last_name, 'role': role,
            })

        user = User.objects.create_user(
            username=username, email=email, password=password1,
            first_name=first_name, last_name=last_name
        )
        profile = user.userprofile
        profile.role = role
        profile.save()
        messages.success(request, 'Account created successfully. Please log in.')
        return redirect('accounts:login')
    return render(request, 'accounts/register.html')


@login_required
def profile(request):
    if request.method == 'POST':
        user = request.user
        user.first_name = request.POST.get('first_name', '').strip()
        user.last_name = request.POST.get('last_name', '').strip()
        user.email = request.POST.get('email', '').strip()
        user.save()
        profile = user.userprofile
        profile.phone = request.POST.get('phone', '').strip()
        profile.address = request.POST.get('address', '').strip()
        profile.save()
        messages.success(request, 'Profile updated successfully.')
        return redirect('accounts:profile')
    return render(request, 'accounts/profile.html')


@login_required
def customer_dashboard(request):
    if not request.user.userprofile.is_customer:
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')

    customer = request.user.userprofile
    today = date.today()

    appointments = Appointment.objects.filter(customer=customer).select_related('business', 'service', 'staff')
    upcoming = appointments.filter(appointment_date__gte=today, status__in=['PENDING', 'CONFIRMED']).order_by('appointment_date', 'start_time')
    completed = appointments.filter(status='COMPLETED').order_by('-appointment_date')[:5]
    cancelled = appointments.filter(status='CANCELLED').order_by('-appointment_date')[:5]

    active_queue = WalkInQueue.objects.filter(
        customer=customer, status__in=['WAITING', 'CALLED', 'SERVING']
    ).select_related('business', 'service').first()

    notifications = customer.notifications.filter(is_read=False).order_by('-created_at')[:5]

    context = {
        'upcoming': upcoming,
        'completed': completed,
        'cancelled': cancelled,
        'active_queue': active_queue,
        'notifications': notifications,
        'total_appointments': appointments.count(),
    }
    return render(request, 'customers/dashboard.html', context)


@login_required
def staff_dashboard(request):
    if not request.user.userprofile.is_staff_role:
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')

    try:
        staff = request.user.staff_profiles.first()
    except Exception:
        staff = None

    if not staff:
        messages.error(request, 'No staff profile associated with your account.')
        return redirect('core:dashboard_redirect')

    business = staff.business
    today = date.today()

    todays_appointments = Appointment.objects.filter(
        business=business, staff=staff, appointment_date=today
    ).select_related('customer', 'service').order_by('start_time')

    waiting_queue = WalkInQueue.objects.filter(
        business=business, status='WAITING'
    ).order_by('token_number')[:10]

    serving = WalkInQueue.objects.filter(
        business=business, status='SERVING'
    ).order_by('token_number').first()

    completed_today = Appointment.objects.filter(
        business=business, staff=staff, status='COMPLETED', appointment_date=today
    ).count()

    upcoming = Appointment.objects.filter(
        business=business, staff=staff, appointment_date__gt=today,
        status__in=['PENDING', 'CONFIRMED']
    ).order_by('appointment_date', 'start_time')[:5]

    context = {
        'staff': staff,
        'business': business,
        'todays_appointments': todays_appointments,
        'waiting_queue': waiting_queue,
        'serving': serving,
        'completed_today': completed_today,
        'upcoming': upcoming,
    }
    return render(request, 'staff/dashboard.html', context)