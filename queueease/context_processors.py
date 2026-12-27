from notifications.models import Notification


def unread_notifications(request):
    """Add unread notification count to every template context."""
    count = 0
    if request.user.is_authenticated:
        try:
            profile = request.user.userprofile
            count = Notification.objects.filter(recipient=profile, is_read=False).count()
        except Exception:
            count = 0
    return {'unread_notifications_count': count}