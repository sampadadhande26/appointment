from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('api.urls')),
    path('accounts/', include(('accounts.urls', 'accounts'), namespace='accounts')),
    path('businesses/', include(('businesses.urls', 'businesses'), namespace='businesses')),
    path('services/', include(('services.urls', 'services'), namespace='services')),
    path('appointments/', include(('appointments.urls', 'appointments'), namespace='appointments')),
    path('queue/', include(('queue_management.urls', 'queue_management'), namespace='queue')),
    path('notifications/', include(('notifications.urls', 'notifications'), namespace='notifications')),
    path('analytics/', include(('analytics.urls', 'analytics'), namespace='analytics')),
    path('reports/', include(('reports.urls', 'reports'), namespace='reports')),
    path('', include(('accounts.urls', 'core'), namespace='core')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)