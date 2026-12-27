from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'businesses', views.BusinessViewSet, basename='business')
router.register(r'services', views.ServiceViewSet, basename='service')
router.register(r'appointments', views.AppointmentViewSet, basename='appointment')
router.register(r'queue', views.QueueViewSet, basename='queue')
router.register(r'notifications', views.NotificationViewSet, basename='notification')

urlpatterns = [
    path('auth/register/', views.api_register, name='api_register'),
    path('auth/login/', views.api_login, name='api_login'),
    path('', include(router.urls)),
]