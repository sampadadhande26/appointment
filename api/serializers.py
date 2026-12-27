from rest_framework import serializers
from django.contrib.auth.models import User
from accounts.models import UserProfile
from businesses.models import Business, BusinessStaff
from services.models import Service
from appointments.models import Appointment
from queue_management.models import WalkInQueue
from notifications.models import Notification


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']


class UserProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    role = serializers.CharField(source='userprofile.role', read_only=True)

    class Meta:
        model = UserProfile
        fields = ['user', 'role', 'phone', 'address']


class BusinessSerializer(serializers.ModelSerializer):
    class Meta:
        model = Business
        fields = ['id', 'name', 'description', 'category', 'address', 'contact_number',
                  'email', 'opening_time', 'closing_time', 'status']


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ['id', 'name', 'description', 'price', 'duration_minutes', 'is_active',
                  'max_bookings_per_slot']


class BusinessStaffSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessStaff
        fields = ['id', 'user', 'employee_id', 'position', 'is_active']


class AppointmentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='customer.user.username', read_only=True)
    service_name = serializers.CharField(source='service.name', read_only=True)
    business_name = serializers.CharField(source='business.name', read_only=True)

    class Meta:
        model = Appointment
        fields = ['id', 'booking_reference', 'customer', 'customer_name', 'business',
                  'business_name', 'service', 'service_name', 'staff', 'appointment_date',
                  'start_time', 'end_time', 'status', 'customer_notes', 'created_at']
        read_only_fields = ['booking_reference', 'status', 'created_at']


class WalkInQueueSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalkInQueue
        fields = ['id', 'token_number', 'customer_name', 'business', 'service',
                  'queue_position', 'status', 'estimated_waiting_minutes', 'created_at']


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'verb', 'message', 'link', 'is_read', 'created_at']


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(required=True, write_only=True, min_length=8)
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField(required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=UserProfile.ROLE_CHOICES, default='CUSTOMER')

    def create(self, validated_data):
        role = validated_data.pop('role', 'CUSTOMER')
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
        )
        user.userprofile.role = role
        user.userprofile.save()
        return user