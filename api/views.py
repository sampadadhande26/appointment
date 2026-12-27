from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.authentication import SessionAuthentication, BasicAuthentication

from django.contrib.auth import authenticate
from django.contrib.auth.models import User

from businesses.models import Business
from services.models import Service
from appointments.models import Appointment
from queue_management.models import WalkInQueue
from notifications.models import Notification

from .serializers import (
    UserSerializer, RegisterSerializer, BusinessSerializer, ServiceSerializer,
    AppointmentSerializer, WalkInQueueSerializer, NotificationSerializer,
)


@api_view(['POST'])
@permission_classes([AllowAny])
def api_register(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response({'detail': 'Account created successfully.'}, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([AllowAny])
def api_login(request):
    username = request.data.get('username')
    password = request.data.get('password')
    user = authenticate(username=username, password=password)
    if user:
        return Response({'detail': 'Logged in.', 'user': UserSerializer(user).data})
    return Response({'detail': 'Invalid credentials.'}, status=status.HTTP_401_UNAUTHORIZED)


class BusinessViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Business.objects.filter(status='ACTIVE')
    serializer_class = BusinessSerializer
    permission_classes = [AllowAny]


class ServiceViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ServiceSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = Service.objects.filter(is_active=True)
        business_id = self.request.query_params.get('business')
        if business_id:
            qs = qs.filter(business_id=business_id)
        return qs


class AppointmentViewSet(viewsets.ModelViewSet):
    serializer_class = AppointmentSerializer
    authentication_classes = [SessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if not hasattr(user, 'userprofile'):
            return Appointment.objects.none()
        role = user.userprofile.role
        if role == 'CUSTOMER':
            return Appointment.objects.filter(customer=user.userprofile)
        if role == 'BUSINESS_ADMIN':
            business = user.owned_businesses.first()
            if business:
                return Appointment.objects.filter(business=business)
            return Appointment.objects.none()
        if role == 'STAFF':
            staff = user.staff_profiles.first()
            if staff:
                return Appointment.objects.filter(staff=staff)
            return Appointment.objects.none()
        return Appointment.objects.none()

    def perform_create(self, serializer):
        serializer.save(customer=self.request.user.userprofile)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        appointment = self.get_object()
        if appointment.status in ['CANCELLED', 'NO_SHOW', 'COMPLETED']:
            return Response({'detail': 'Cannot cancel.'}, status=status.HTTP_400_BAD_REQUEST)
        appointment.status = 'CANCELLED'
        appointment.save()
        return Response({'detail': 'Appointment cancelled.'})


class QueueViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = WalkInQueueSerializer
    authentication_classes = [SessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if not hasattr(user, 'userprofile'):
            return WalkInQueue.objects.none()
        if user.userprofile.role == 'CUSTOMER':
            return WalkInQueue.objects.filter(customer=user.userprofile)
        if user.userprofile.role == 'BUSINESS_ADMIN':
            business = user.owned_businesses.first()
            if business:
                return WalkInQueue.objects.filter(business=business)
            return WalkInQueue.objects.none()
        if user.userprofile.role == 'STAFF':
            staff = user.staff_profiles.first()
            if staff:
                return WalkInQueue.objects.filter(business=staff.business)
            return WalkInQueue.objects.none()
        return WalkInQueue.objects.none()

    @action(detail=False, methods=['get'])
    def position(self, request):
        token = request.query_params.get('token')
        business_id = request.query_params.get('business')
        try:
            q = WalkInQueue.objects.get(token_number=token, business_id=business_id)
            return Response({'position': q.queue_position, 'status': q.status,
                             'estimated_wait': q.estimated_waiting_minutes})
        except WalkInQueue.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    authentication_classes = [SessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if not hasattr(user, 'userprofile'):
            return Notification.objects.none()
        return Notification.objects.filter(recipient=user.userprofile)

    @action(detail=True, methods=['post'])
    def read(self, request, pk=None):
        notification = self.get_object()
        notification.is_read = True
        notification.save()
        return Response({'detail': 'Marked as read.'})


