import json
from datetime import datetime, date, timedelta
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from businesses.models import Business, BusinessHoliday, BusinessStaff, StaffAvailability
from services.models import Service
from .models import Appointment
from notifications.models import Notification


def _is_role(user, role):
    return user.is_authenticated and hasattr(user, 'userprofile') and user.userprofile.role == role


def _generate_slots(business, service, staff, appointment_date):
    slots = []
    opening = business.opening_time
    closing = business.closing_time
    duration = timedelta(minutes=service.duration_minutes)
    if BusinessHoliday.objects.filter(business=business, date=appointment_date, is_closed=True).exists():
        return slots
    dow = appointment_date.weekday()
    if staff:
        avail = StaffAvailability.objects.filter(staff=staff, day_of_week=dow, is_available=True).first()
        if not avail:
            return slots
        start_dt = datetime.combine(appointment_date, max(opening, avail.start_time))
        end_dt = datetime.combine(appointment_date, min(closing, avail.end_time))
    else:
        start_dt = datetime.combine(appointment_date, opening)
        end_dt = datetime.combine(appointment_date, closing)
    current = start_dt
    while current + duration <= end_dt:
        slot_start = current.time()
        slot_end = (current + duration).time()
        conflict = False
        if staff:
            conflict = Appointment.objects.filter(
                staff=staff, appointment_date=appointment_date,
                status__in=['PENDING', 'CONFIRMED', 'CHECKED_IN', 'IN_PROGRESS'],
            ).filter(start_time__lt=slot_end, end_time__gt=slot_start).exists()
        if not conflict:
            slots.append((slot_start, slot_end))
        current += duration
    return slots


@login_required
def book_appointment(request):
    if not _is_role(request.user, 'CUSTOMER'):
        messages.error(request, 'Only customers can book appointments.')
        return redirect('core:dashboard_redirect')

    businesses = Business.objects.filter(status='ACTIVE')
    context = {'businesses': businesses}

    business_id = request.GET.get('business') or request.POST.get('business')
    service_id = request.GET.get('service') or request.POST.get('service')
    staff_id = request.GET.get('staff') or request.POST.get('staff')
    selected_date = request.GET.get('date') or request.POST.get('date')

    business = None
    service = None
    staff = None
    services = []
    staff_members = []
    available_slots = []
    selected_date_obj = None

    if business_id:
        try:
            business = Business.objects.get(pk=business_id, status='ACTIVE')
            services = business.services.filter(is_active=True)
        except Business.DoesNotExist:
            messages.error(request, 'Business not found.')

    if business and service_id:
        try:
            service = Service.objects.get(pk=service_id, business=business, is_active=True)
            staff_members = business.staff_members.filter(is_active=True, assigned_services=service)
        except Service.DoesNotExist:
            messages.error(request, 'Service not found.')

    if selected_date:
        try:
            selected_date_obj = datetime.strptime(selected_date, '%Y-%m-%d').date()
            if selected_date_obj < date.today():
                messages.error(request, 'Cannot book for past dates.')
                selected_date_obj = None
        except ValueError:
            messages.error(request, 'Invalid date.')

    if business and service and selected_date_obj:
        staff_obj = None
        if staff_id:
            try:
                staff_obj = BusinessStaff.objects.get(pk=staff_id, business=business, is_active=True)
            except BusinessStaff.DoesNotExist:
                staff_obj = None
        available_slots = _generate_slots(business, service, staff_obj, selected_date_obj)

    if request.method == 'POST' and business and service and selected_date_obj:
        start_time_str = request.POST.get('start_time')
        staff_id = request.POST.get('staff') or None
        customer_notes = request.POST.get('customer_notes', '')

        try:
            start_time = datetime.strptime(start_time_str, '%H:%M').time()
        except (ValueError, TypeError):
            messages.error(request, 'Invalid time slot.')
            return redirect(f"{request.path}?business={business.id}&service={service.id}&date={selected_date}")

        duration = timedelta(minutes=service.duration_minutes)
        end_dt = datetime.combine(selected_date_obj, start_time) + duration
        end_time = end_dt.time()

        staff_obj = None
        if staff_id:
            try:
                staff_obj = BusinessStaff.objects.get(pk=staff_id, business=business, is_active=True)
            except BusinessStaff.DoesNotExist:
                staff_obj = None

        slots = _generate_slots(business, service, staff_obj, selected_date_obj)
        if (start_time, end_time) not in slots:
            messages.error(request, 'The selected slot is no longer available.')
            return redirect(f"{request.path}?business={business.id}&service={service.id}&date={selected_date}")

        if start_time < business.opening_time or end_time > business.closing_time:
            messages.error(request, 'Appointment outside operating hours.')
            return redirect(f"{request.path}?business={business.id}&service={service.id}&date={selected_date}")

        try:
            with transaction.atomic():
                import random, string
                ref = 'QE' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
                appointment = Appointment.objects.create(
                    customer=request.user.userprofile,
                    business=business,
                    service=service,
                    staff=staff_obj,
                    appointment_date=selected_date_obj,
                    start_time=start_time,
                    end_time=end_time,
                    booking_reference=ref,
                    status='PENDING',
                    customer_notes=customer_notes,
                )
                owner = business.owner
                Notification.objects.create(
                    recipient=owner.userprofile,
                    actor=request.user,
                    verb='New appointment booked',
                    message=f'{appointment.customer.user.username} booked {service.name} for {selected_date} {start_time_str}.',
                    link=f'/appointments/{appointment.id}/',
                )
                if staff_obj:
                    Notification.objects.create(
                        recipient=staff_obj.user.userprofile,
                        actor=request.user,
                        verb='New appointment assigned',
                        message=f'You have a new appointment: {service.name} on {selected_date} at {start_time_str}.',
                        link=f'/appointments/{appointment.id}/',
                    )
            messages.success(request, f'Appointment booked! Reference: {ref}')
            return redirect('appointments:detail', pk=appointment.pk)
        except Exception as e:
            messages.error(request, f'Booking failed: {str(e)}')

    context.update({
        'business': business,
        'service': service,
        'services': services,
        'staff_members': staff_members,
        'selected_staff': int(staff_id) if staff_id else None,
        'selected_date': selected_date,
        'selected_date_obj': selected_date_obj,
        'available_slots': available_slots,
    })
    return render(request, 'appointments/book.html', context)


@login_required
def my_appointments(request):
    if not _is_role(request.user, 'CUSTOMER'):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    appointments = Appointment.objects.filter(customer=request.user.userprofile).select_related('business', 'service', 'staff')
    status_filter = request.GET.get('status')
    if status_filter:
        appointments = appointments.filter(status=status_filter)
    context = {
        'appointments': appointments,
        'status_filter': status_filter,
        'status_choices': Appointment.STATUS_CHOICES,
    }
    return render(request, 'appointments/my_appointments.html', context)


@login_required
def appointment_detail(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    if _is_role(request.user, 'CUSTOMER') and appointment.customer != request.user.userprofile:
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    return render(request, 'appointments/detail.html', {'appointment': appointment})


@login_required
def cancel_appointment(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    if not _is_role(request.user, 'CUSTOMER') or appointment.customer != request.user.userprofile:
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    if appointment.status in ['CANCELLED', 'NO_SHOW', 'COMPLETED']:
        messages.error(request, 'This appointment cannot be cancelled.')
        return redirect('appointments:detail', pk=pk)
    if request.method == 'POST':
        appointment.status = 'CANCELLED'
        appointment.save()
        Notification.objects.create(
            recipient=appointment.business.owner.userprofile,
            actor=request.user,
            verb='Appointment cancelled',
            message=f'{appointment.customer.user.username} cancelled {appointment.service.name} ({appointment.booking_reference}).',
            link=f'/appointments/{appointment.id}/',
        )
        messages.success(request, 'Appointment cancelled successfully.')
        return redirect('appointments:my_appointments')
    return render(request, 'appointments/cancel_confirm.html', {'appointment': appointment})


@login_required
def reschedule_appointment(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    if not _is_role(request.user, 'CUSTOMER') or appointment.customer != request.user.userprofile:
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    if appointment.status in ['CANCELLED', 'NO_SHOW', 'COMPLETED']:
        messages.error(request, 'This appointment cannot be rescheduled.')
        return redirect('appointments:detail', pk=pk)

    if request.method == 'POST':
        new_date = request.POST.get('date')
        new_time = request.POST.get('start_time')
        try:
            new_date_obj = datetime.strptime(new_date, '%Y-%m-%d').date()
            new_start = datetime.strptime(new_time, '%H:%M').time()
        except (ValueError, TypeError):
            messages.error(request, 'Invalid date or time.')
            return redirect('appointments:reschedule', pk=pk)

        duration = timedelta(minutes=appointment.service.duration_minutes)
        new_end_dt = datetime.combine(new_date_obj, new_start) + duration
        new_end = new_end_dt.time()

        slots = _generate_slots(appointment.business, appointment.service, appointment.staff, new_date_obj)
        if (new_start, new_end) not in slots:
            messages.error(request, 'Selected slot is unavailable.')
            return redirect('appointments:reschedule', pk=pk)

        appointment.appointment_date = new_date_obj
        appointment.start_time = new_start
        appointment.end_time = new_end
        appointment.status = 'PENDING'
        appointment.save()
        messages.success(request, 'Appointment rescheduled. It is now pending confirmation.')
        return redirect('appointments:detail', pk=appointment.pk)

    return render(request, 'appointments/reschedule.html', {'appointment': appointment})


@require_http_methods(["GET"])
@login_required
def calendar_view(request):
    """Calendar view - displays appointments in calendar format."""
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    
    # Get business context based on user role
    business = None
    if hasattr(request.user, 'userprofile'):
        if request.user.userprofile.role == 'BUSINESS_ADMIN':
            business = request.user.owned_businesses.first()
        elif request.user.userprofile.role == 'STAFF':
            staff = request.user.staff_profiles.first()
            if staff:
                business = staff.business
    
    appointments = Appointment.objects.none()
    appts_data = []
    if business:
        appointments = Appointment.objects.filter(business=business).select_related('customer', 'service', 'staff')
    elif hasattr(request.user, 'userprofile') and request.user.userprofile.role == 'CUSTOMER':
        appointments = Appointment.objects.filter(customer=request.user.userprofile).select_related('business', 'service', 'staff')
    
    for a in appointments:
        appts_data.append({
            'appointment_date': a.appointment_date.isoformat(),
            'start_time': a.start_time.strftime('%H:%M'),
            'booking_reference': a.booking_reference,
            'service_name': a.service.name,
            'status': a.status,
        })

    context = {
        'business': business,
        'appointments': appointments,
        'appts_json': json.dumps(appts_data),
    }
    return render(request, 'appointments/calendar.html', context)


@require_http_methods(["GET"])
@login_required
def available_slots_api(request):
    business_id = request.GET.get('business')
    service_id = request.GET.get('service')
    staff_id = request.GET.get('staff') or None
    date_str = request.GET.get('date')
    if not (business_id and service_id and date_str):
        return JsonResponse({'error': 'Missing parameters'}, status=400)
    try:
        business = Business.objects.get(pk=business_id)
        service = Service.objects.get(pk=service_id, business=business)
        selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        staff_obj = None
        if staff_id:
            staff_obj = BusinessStaff.objects.get(pk=staff_id, business=business)
        slots = _generate_slots(business, service, staff_obj, selected_date)
        data = [{'start': s[0].strftime('%H:%M'), 'end': s[1].strftime('%H:%M')} for s in slots]
        return JsonResponse({'slots': data})
    except (Business.DoesNotExist, Service.DoesNotExist, BusinessStaff.DoesNotExist, ValueError):
        return JsonResponse({'error': 'Invalid parameters'}, status=400)