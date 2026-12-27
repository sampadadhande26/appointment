from django.urls import path
from . import views

app_name = 'appointments'

urlpatterns = [
    path('book/', views.book_appointment, name='book'),
    path('my/', views.my_appointments, name='my_appointments'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('<int:pk>/', views.appointment_detail, name='detail'),
    path('<int:pk>/cancel/', views.cancel_appointment, name='cancel'),
    path('<int:pk>/reschedule/', views.reschedule_appointment, name='reschedule'),
    path('api/slots/', views.available_slots_api, name='api_slots'),
]