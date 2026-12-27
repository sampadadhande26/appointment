from django.db import models
from django.contrib.auth.models import User


class Business(models.Model):
    STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('INACTIVE', 'Inactive'),
    ]
    CATEGORY_CHOICES = [
        ('SALON', 'Salon / Spa'),
        ('CLINIC', 'Clinic'),
        ('SERVICE_CENTER', 'Service Center'),
        ('CONSULTING', 'Consulting'),
        ('OTHER', 'Other'),
    ]

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='OTHER')
    address = models.CharField(max_length=255, blank=True)
    contact_number = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    logo = models.ImageField(upload_to='business_logos/', blank=True, null=True)
    opening_time = models.TimeField()
    closing_time = models.TimeField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='ACTIVE')
    created_at = models.DateTimeField(auto_now_add=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='owned_businesses')

    class Meta:
        ordering = ['name']
        indexes = [models.Index(fields=['status', 'category'])]

    def __str__(self):
        return self.name


class BusinessStaff(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='staff_members')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='staff_profiles')
    employee_id = models.CharField(max_length=50, blank=True)
    position = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    assigned_services = models.ManyToManyField('services.Service', related_name='assigned_staff', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = (('business', 'user'),)
        indexes = [models.Index(fields=['business', 'is_active'])]

    def __str__(self):
        return f"{self.user.username} - {self.business.name}"


class StaffAvailability(models.Model):
    staff = models.ForeignKey(BusinessStaff, on_delete=models.CASCADE, related_name='availabilities')
    # 0 = Monday, 6 = Sunday
    day_of_week = models.PositiveIntegerField(default=0)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_available = models.BooleanField(default=True)

    class Meta:
        unique_together = (('staff', 'day_of_week'),)
        indexes = [models.Index(fields=['staff', 'day_of_week'])]


class BusinessHoliday(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='holidays')
    date = models.DateField()
    reason = models.CharField(max_length=200, blank=True)
    is_closed = models.BooleanField(default=True)

    class Meta:
        unique_together = (('business', 'date'),)
        indexes = [models.Index(fields=['business', 'date'])]