from datetime import datetime
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from django.db.models import Count

from businesses.models import Business
from appointments.models import Appointment
from queue_management.models import WalkInQueue

import openpyxl
from openpyxl.utils import get_column_letter
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet


def _is_business_admin(user):
    return user.is_authenticated and hasattr(user, 'userprofile') and user.userprofile.role == 'BUSINESS_ADMIN'


def _get_owned_business(user):
    return Business.objects.filter(owner=user).first()


@login_required
def report_list(request):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    services = business.services.all()
    staff = business.staff_members.all()
    context = {
        'business': business,
        'services': services,
        'staff': staff,
        'report_types': [
            ('daily', 'Daily Appointment Report'),
            ('monthly', 'Monthly Appointment Report'),
            ('services', 'Service Performance Report'),
            ('staff', 'Staff Performance Report'),
            ('customers', 'Customer Booking Report'),
            ('queue', 'Queue Activity Report'),
        ],
    }
    return render(request, 'reports/list.html', context)


def _apply_filters(queryset, request, date_field='appointment_date'):
    start = request.GET.get('start_date')
    end = request.GET.get('end_date')
    service = request.GET.get('service')
    staff = request.GET.get('staff')
    if start:
        try:
            queryset = queryset.filter(**{f'{date_field}__gte': datetime.strptime(start, '%Y-%m-%d').date()})
        except ValueError:
            pass
    if end:
        try:
            queryset = queryset.filter(**{f'{date_field}__lte': datetime.strptime(end, '%Y-%m-%d').date()})
        except ValueError:
            pass
    if service:
        queryset = queryset.filter(service_id=service)
    if staff:
        queryset = queryset.filter(staff_id=staff)
    return queryset


@login_required
def export_report(request, report_type):
    if not _is_business_admin(request.user):
        messages.error(request, 'Access denied.')
        return redirect('core:dashboard_redirect')
    business = _get_owned_business(request.user)
    if not business:
        return redirect('businesses:business_create')
    fmt = request.GET.get('format', 'excel')
    if report_type == 'daily':
        qs = _apply_filters(Appointment.objects.filter(business=business), request)
        title = 'Daily Appointment Report'
        headers = ['Reference', 'Customer', 'Service', 'Staff', 'Date', 'Start Time', 'End Time', 'Status']
        rows = [[a.booking_reference, a.customer.user.username, a.service.name,
                 a.staff.user.username if a.staff else '-', str(a.appointment_date),
                 str(a.start_time), str(a.end_time), a.get_status_display()] for a in qs]
    elif report_type == 'monthly':
        qs = _apply_filters(Appointment.objects.filter(business=business), request)
        title = 'Monthly Appointment Report'
        headers = ['Reference', 'Customer', 'Service', 'Date', 'Status', 'Created At']
        rows = [[a.booking_reference, a.customer.user.username, a.service.name,
                 str(a.appointment_date), a.get_status_display(), str(a.created_at)] for a in qs]
    elif report_type == 'services':
        qs = Appointment.objects.filter(business=business).values('service__name').annotate(count=Count('id')).order_by('-count')
        title = 'Service Performance Report'
        headers = ['Service', 'Total Bookings']
        rows = [[s['service__name'], s['count']] for s in qs]
    elif report_type == 'staff':
        qs = Appointment.objects.filter(business=business, staff__isnull=False).values('staff__user__username').annotate(count=Count('id')).order_by('-count')
        title = 'Staff Performance Report'
        headers = ['Staff', 'Completed Appointments']
        rows = [[s['staff__user__username'], s['count']] for s in qs]
    elif report_type == 'customers':
        qs = Appointment.objects.filter(business=business).values('customer__user__username').annotate(count=Count('id')).order_by('-count')
        title = 'Customer Booking Report'
        headers = ['Customer', 'Total Bookings']
        rows = [[c['customer__user__username'], c['count']] for c in qs]
    elif report_type == 'queue':
        qs = _apply_filters(WalkInQueue.objects.filter(business=business), request, date_field='created_at__date')
        title = 'Queue Activity Report'
        headers = ['Token', 'Customer', 'Service', 'Status', 'Position', 'Created At']
        rows = [[q.token_number, q.customer_name, q.service.name if q.service else '-',
                 q.get_status_display(), q.queue_position, str(q.created_at)] for q in qs]
    else:
        messages.error(request, 'Invalid report type.')
        return redirect('reports:list')

    if fmt == 'pdf':
        return _export_pdf(title, headers, rows, business.name)
    return _export_excel(title, headers, rows, business.name)


def _export_excel(title, headers, rows, business_name):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title[:31]
    ws.append([f'{business_name} - {title}'])
    ws.append([])
    ws.append(headers)
    for row in rows:
        ws.append(row)
    for i in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(i)].width = 18
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="{title.replace(" ", "_")}.xlsx"'
    wb.save(response)
    return response


def _export_pdf(title, headers, rows, business_name):
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{title.replace(" ", "_")}.pdf"'
    doc = SimpleDocTemplate(response, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = []
    elements.append(Paragraph(f'{business_name} - {title}', styles['Title']))
    elements.append(Spacer(1, 12))
    data = [headers] + rows
    table = Table(data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4f46e5')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f3f4f6')]),
    ]))
    elements.append(table)
    doc.build(elements)
    return response