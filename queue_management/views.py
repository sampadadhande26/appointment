from datetime import datetime, date
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from businesses.models import Business, BusinessStaff
from services.models import Service
from .models import WalkInQueue, QueueCounter, QueueStatusHistory
from notifications.models import Notification


def _is_role(user, role):
    return user.is_authenticated and hasattr(user, 'userprofile') and user.userprofile.role == role


def _is_staff_or_admin(user):
    return user.is_authenticated and hasattr(user, 'userprofile') and user.userprofile.role in ('STAFF', 'BUSINESS_ADMIN')


def _get_business_for_user(user):
    if not hasattr(user, 'userprofile'):
        return None
    if user.userprofile.role == 'BUSINESS_ADMIN':
        return user.owned_businesses.first()
    if user.userprofile.role == 'STAFF':
        try:
            return user.staff_profiles.first().business
        except BusinessStaff.DoesNotExist:
            return None
    return None


@login_required
def join_queue(request):
    if not _is_role(request.user, 'CUSTOMER'):
        messages.error(request, 'Only customers can join the walk-in queue.')
        return redirect('core:dashboard_redirect')

    businesses = Business.objects.filter(status='ACTIVE')
    context = {'businesses': businesses}

    business_id = request.GET.get('business') or request.POST.get('business')
    service_id = request.GET.get('service') or request.POST.get('service')

    business = None
    service = None
    services = []

    if business_id:
        try:
            business = Business.objects.get(pk=business_id, status='ACTIVE')
            services = business.services.filter(is_active=True)
        except Business.DoesNotExist:
            messages.error(request, 'Business not found.')

    if business and service_id:
        try:
            service = Service.objects.get(pk=service_id, business=business, is_active=True)
        except Service.DoesNotExist:
            messages.error(request, 'Service not found.')

    if request.method == 'POST' and business and service:
        customer_name = request.POST.get('customer_name', '').strip() or request.user.get_full_name() or request.user.username
        try:
            with transaction.atomic():
                today = date.today()
                counter, _ = QueueCounter.objects.select_for_update().get_or_create(
                    business=business, service=service, date=today,
                    defaults={'last_number': 0},
                )
                counter.last_number += 1
                counter.save()
                token = f'Q{counter.last_number:03d}'
                waiting_ahead = WalkInQueue.objects.filter(
                    business=business, service=service, status='WAITING'
                ).count()
                est_wait = waiting_ahead * service.duration_minutes
                queue_entry = WalkInQueue.objects.create(
                    customer=request.user.userprofile,
                    customer_name=customer_name,
                    business=business,
                    service=service,
                    token_number=token,
                    queue_position=waiting_ahead + 1,
                    status='WAITING',
                    estimated_waiting_minutes=est_wait,
                )
                Notification.objects.create(
                    recipient=business.owner.userprofile,
                    actor=request.user,
                    verb='Walk-in token generated',
                    message=f'{customer_name} joined the queue for {service.name} with token {token}.',
                    link='/queue/status/',
                )
            messages.success(request, f'Token {token} generated. Position: {queue_entry.queue_position}.')
            return redirect('queue:status')
        except Exception as e:
            messages.error(request, f'Failed to generate token: {str(e)}')

    context.update({
        'business': business,
        'service': service,
        'services': services,
    })
    return render(request, 'queue/join.html', context)


@login_required
def queue_status(request):
    if _is_role(request.user, 'CUSTOMER'):
        active = WalkInQueue.objects.filter(
            customer=request.user.userprofile,
            status__in=['WAITING', 'CALLED', 'SERVING'],
        ).select_related('business', 'service').order_by('-created_at').first()
        return render(request, 'queue/status.html', {'active': active})

    if not _is_staff_or_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')

    business = _get_business_for_user(request.user)
    if not business:
        messages.error(request, 'No business associated with your account.')
        return redirect('core:dashboard_redirect')

    waiting = WalkInQueue.objects.filter(business=business, status='WAITING').order_by('token_number')
    called = WalkInQueue.objects.filter(business=business, status='CALLED').order_by('token_number').first()
    serving = WalkInQueue.objects.filter(business=business, status='SERVING').order_by('token_number').first()
    today = date.today()
    completed_today = WalkInQueue.objects.filter(business=business, status='COMPLETED', created_at__date=today)

    context = {
        'business': business,
        'waiting': waiting,
        'called': called,
        'serving': serving,
        'completed_today': completed_today,
    }
    return render(request, 'queue/staff_status.html', context)


@login_required
@require_http_methods(["POST"])
def call_next(request):
    if not _is_staff_or_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_business_for_user(request.user)
    if not business:
        messages.error(request, 'No business associated.')
        return redirect('core:dashboard_redirect')
    next_entry = WalkInQueue.objects.filter(business=business, status='WAITING').order_by('token_number').first()
    if not next_entry:
        messages.info(request, 'No customers waiting in the queue.')
        return redirect('queue:status')
    with transaction.atomic():
        next_entry.status = 'CALLED'
        next_entry.called_at = datetime.now()
        next_entry.save()
        QueueStatusHistory.objects.create(
            queue_entry=next_entry, status='CALLED', changed_by=request.user,
            notes='Token called by staff.'
        )
        Notification.objects.create(
            recipient=next_entry.customer,
            actor=request.user,
            verb='Your turn is called',
            message=f'Token {next_entry.token_number} for {next_entry.service.name} at {next_entry.business.name} has been called.',
            link='/queue/status/',
        )
    messages.success(request, f'Token {next_entry.token_number} called.')
    return redirect('queue:status')


@login_required
@require_http_methods(["POST"])
def start_service(request, pk):
    if not _is_staff_or_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    entry = get_object_or_404(WalkInQueue, pk=pk)
    business = _get_business_for_user(request.user)
    if not business or entry.business != business:
        messages.error(request, 'Access denied.')
        return redirect('queue:status')
    with transaction.atomic():
        entry.status = 'SERVING'
        entry.started_at = datetime.now()
        entry.save()
        QueueStatusHistory.objects.create(
            queue_entry=entry, status='SERVING', changed_by=request.user,
            notes='Service started.'
        )
    messages.success(request, f'Started service for token {entry.token_number}.')
    return redirect('queue:status')


@login_required
@require_http_methods(["POST"])
def complete_service(request, pk):
    if not _is_staff_or_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    entry = get_object_or_404(WalkInQueue, pk=pk)
    business = _get_business_for_user(request.user)
    if not business or entry.business != business:
        messages.error(request, 'Access denied.')
        return redirect('queue:status')
    with transaction.atomic():
        entry.status = 'COMPLETED'
        entry.completed_at = datetime.now()
        entry.save()
        QueueStatusHistory.objects.create(
            queue_entry=entry, status='COMPLETED', changed_by=request.user,
            notes='Service completed.'
        )
    messages.success(request, f'Token {entry.token_number} service completed.')
    return redirect('queue:status')


@login_required
@require_http_methods(["POST"])
def mark_no_show(request, pk):
    if not _is_staff_or_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    entry = get_object_or_404(WalkInQueue, pk=pk)
    business = _get_business_for_user(request.user)
    if not business or entry.business != business:
        messages.error(request, 'Access denied.')
        return redirect('queue:status')
    with transaction.atomic():
        entry.status = 'NO_SHOW'
        entry.save()
        QueueStatusHistory.objects.create(
            queue_entry=entry, status='NO_SHOW', changed_by=request.user,
            notes='Customer marked as no-show.'
        )
    messages.success(request, f'Token {entry.token_number} marked as no-show.')
    return redirect('queue:status')