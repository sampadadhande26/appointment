from django.db import models
from accounts.models import UserProfile
from businesses.models import Business
from services.models import Service
from django.contrib.auth.models import User


class WalkInQueue(models.Model):
    STATUS_CHOICES = [
        ('WAITING', 'Waiting'),
        ('CALLED', 'Called'),
        ('SERVING', 'Serving'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
        ('NO_SHOW', 'No Show'),
    ]

    customer = models.ForeignKey(UserProfile, on_delete=models.CASCADE, null=True, blank=True, related_name='queue_entries')
    customer_name = models.CharField(max_length=100, blank=True)
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='queue_entries')
    service = models.ForeignKey(Service, on_delete=models.CASCADE, null=True, blank=True, related_name='queue_entries')
    token_number = models.CharField(max_length=20)
    queue_position = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='WAITING')
    estimated_waiting_minutes = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    called_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['business', 'token_number']
        indexes = [
            models.Index(fields=['business', 'status']),
            models.Index(fields=['token_number']),
        ]

    def __str__(self):
        return f"{self.token_number} - {self.business.name}"


class QueueCounter(models.Model):
    business = models.ForeignKey(Business, on_delete=models.CASCADE, related_name='queue_counters')
    service = models.ForeignKey(Service, on_delete=models.CASCADE, null=True, blank=True, related_name='queue_counters')
    date = models.DateField()
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = (('business', 'service', 'date'),)
        indexes = [models.Index(fields=['business', 'date'])]


class QueueStatusHistory(models.Model):
    queue_entry = models.ForeignKey(WalkInQueue, on_delete=models.CASCADE, related_name='status_history')
    status = models.CharField(max_length=20, choices=WalkInQueue.STATUS_CHOICES)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-changed_at']