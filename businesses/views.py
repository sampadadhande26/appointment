from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django import forms
from .models import Business, BusinessStaff, StaffAvailability, BusinessHoliday
from services.models import Service


class BusinessForm(forms.ModelForm):
    class Meta:
        model = Business
        fields = ['name', 'description', 'category', 'address', 'contact_number',
                  'email', 'logo', 'opening_time', 'closing_time', 'status']
        widgets = {
            'opening_time': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'closing_time': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
        }


def _is_business_admin(user):
    return user.is_authenticated and hasattr(user, 'userprofile') and user.userprofile.role == 'BUSINESS_ADMIN'


def _get_owned_business(user):
    return Business.objects.filter(owner=user).first()


def business_list(request):
    businesses = Business.objects.filter(status='ACTIVE')
    return render(request, 'businesses/list.html', {'businesses': businesses})


def business_detail(request, pk):
    business = get_object_or_404(Business, pk=pk)
    return render(request, 'businesses/detail.html', {'business': business})


@login_required
def business_create(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Only business admins can create a business.')
        return redirect('core:dashboard_redirect')
    if _get_owned_business(request.user):
        messages.info(request, 'You already own a business.')
        return redirect('businesses:business_manage')
    if request.method == 'POST':
        form = BusinessForm(request.POST, request.FILES)
        if form.is_valid():
            business = form.save(commit=False)
            business.owner = request.user
            business.save()
            messages.success(request, f'Business "{business.name}" created.')
            return redirect('businesses:business_manage')
    else:
        form = BusinessForm()
    return render(request, 'businesses/form.html', {'form': form, 'title': 'Create Business'})


@login_required
def business_manage(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    return render(request, 'businesses/manage.html', {'business': business})


@login_required
def business_edit(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    if request.method == 'POST':
        form = BusinessForm(request.POST, request.FILES, instance=business)
        if form.is_valid():
            form.save()
            messages.success(request, 'Business profile updated.')
            return redirect('businesses:business_manage')
    else:
        form = BusinessForm(instance=business)
    return render(request, 'businesses/form.html', {'form': form, 'title': 'Edit Business', 'business': business})


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ['name', 'description', 'price', 'duration_minutes', 'is_active', 'max_bookings_per_slot']
        widgets = {
            'price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'duration_minutes': forms.NumberInput(attrs={'class': 'form-control', 'min': '5'}),
            'max_bookings_per_slot': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
        }


@login_required
def service_list(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    services = business.services.all()
    return render(request, 'services/manage.html', {'business': business, 'services': services})


@login_required
def service_create(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    if request.method == 'POST':
        form = ServiceForm(request.POST)
        if form.is_valid():
            service = form.save(commit=False)
            service.business = business
            service.save()
            messages.success(request, f'Service "{service.name}" added.')
            return redirect('businesses:service_list')
    else:
        form = ServiceForm()
    return render(request, 'services/form.html', {'form': form, 'business': business, 'title': 'Add Service'})


@login_required
def service_edit(request, pk):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    service = get_object_or_404(Service, pk=pk, business=business)
    if request.method == 'POST':
        form = ServiceForm(request.POST, instance=service)
        if form.is_valid():
            form.save()
            messages.success(request, 'Service updated.')
            return redirect('businesses:service_list')
    else:
        form = ServiceForm(instance=service)
    return render(request, 'services/form.html', {'form': form, 'business': business, 'title': 'Edit Service', 'service': service})


@login_required
def service_delete(request, pk):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    service = get_object_or_404(Service, pk=pk, business=business)
    if request.method == 'POST':
        service.delete()
        messages.success(request, 'Service deleted.')
        return redirect('businesses:service_list')
    return render(request, 'services/delete_confirm.html', {'service': service, 'business': business})


@login_required
def staff_list(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    staff = business.staff_members.all().select_related('user')
    return render(request, 'businesses/staff_list.html', {'business': business, 'staff': staff})


@login_required
def staff_add(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    from accounts.models import UserProfile
    from django.contrib.auth.models import User
    available_users = User.objects.filter(userprofile__role='STAFF').exclude(
        staff_profiles__business=business
    )
    if request.method == 'POST':
        user_id = request.POST.get('user')
        position = request.POST.get('position', '')
        employee_id = request.POST.get('employee_id', '')
        try:
            user = User.objects.get(pk=user_id)
            BusinessStaff.objects.create(
                business=business, user=user, position=position, employee_id=employee_id
            )
            messages.success(request, f'{user.username} added as staff.')
            return redirect('businesses:staff_list')
        except User.DoesNotExist:
            messages.error(request, 'Invalid staff selection.')
    return render(request, 'businesses/staff_add.html', {'business': business, 'available_users': available_users})


@login_required
def schedule_list(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    staff = business.staff_members.all()
    holidays = business.holidays.all()
    return render(request, 'businesses/schedule.html', {'business': business, 'staff': staff, 'holidays': holidays})


@login_required
def holiday_add(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    if request.method == 'POST':
        date = request.POST.get('date')
        reason = request.POST.get('reason', '')
        is_closed = request.POST.get('is_closed') == 'on'
        try:
            import datetime
            d = datetime.datetime.strptime(date, '%Y-%m-%d').date()
            BusinessHoliday.objects.update_or_create(business=business, date=d,
                                                     defaults={'reason': reason, 'is_closed': is_closed})
            messages.success(request, 'Holiday saved.')
            return redirect('businesses:schedule_list')
        except (ValueError, TypeError):
            messages.error(request, 'Invalid date.')
    return render(request, 'businesses/holiday_add.html', {'business': business})