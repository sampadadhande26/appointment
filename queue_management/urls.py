from django.urls import path
from . import views

app_name = 'queue'

urlpatterns = [
    path('join/', views.join_queue, name='join'),
    path('status/', views.queue_status, name='status'),
    path('call-next/', views.call_next, name='call_next'),
    path('<int:pk>/start-service/', views.start_service, name='start_service'),
    path('<int:pk>/complete-service/', views.complete_service, name='complete_service'),
    path('<int:pk>/no-show/', views.mark_no_show, name='mark_no_show'),
]