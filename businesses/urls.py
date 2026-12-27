from django.urls import path
from . import views

app_name = 'businesses'

urlpatterns = [
    path('', views.business_list, name='business_list'),
    path('<int:pk>/', views.business_detail, name='business_detail'),
    path('create/', views.business_create, name='business_create'),
    path('manage/', views.business_manage, name='business_manage'),
    path('edit/', views.business_edit, name='business_edit'),
    path('services/', views.service_list, name='service_list'),
    path('services/create/', views.service_create, name='service_create'),
    path('services/<int:pk>/edit/', views.service_edit, name='service_edit'),
    path('services/<int:pk>/delete/', views.service_delete, name='service_delete'),
    path('staff/', views.staff_list, name='staff_list'),
    path('staff/add/', views.staff_add, name='staff_add'),
    path('schedule/', views.schedule_list, name='schedule_list'),
    path('schedule/holiday/add/', views.holiday_add, name='holiday_add'),
]