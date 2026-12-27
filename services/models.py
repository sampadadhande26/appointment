from django.db import models


class Service(models.Model):
    business = models.ForeignKey('businesses.Business', on_delete=models.CASCADE, related_name='services')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    duration_minutes = models.PositiveIntegerField(default=30, help_text='Duration in minutes')
    is_active = models.BooleanField(default=True)
    max_bookings_per_slot = models.PositiveIntegerField(default=1, help_text='Max bookings per time slot')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        indexes = [models.Index(fields=['business', 'is_active'])]

    def __str__(self):
        return f"{self.name} ({self.business.name})"