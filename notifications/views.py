from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from .models import Notification


@login_required
def notification_list(request):
    notifications = request.user.userprofile.notifications.all().order_by('-created_at')
    unread_count = notifications.filter(is_read=False).count()
    return render(request, 'notifications/list.html', {
        'notifications': notifications,
        'unread_count': unread_count,
    })


@login_required
def mark_read(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user.userprofile)
    notification.is_read = True
    notification.save()
    messages.success(request, 'Notification marked as read.')
    return redirect('notifications:list')


@login_required
@require_http_methods(["POST"])
def mark_all_read(request):
    request.user.userprofile.notifications.filter(is_read=False).update(is_read=True)
    return JsonResponse({'status': 'ok'})