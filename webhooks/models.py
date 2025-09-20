from django.db import models

class SentMessage(models.Model):
    external_id = models.CharField(max_length=255, unique=True)
    phone = models.CharField(max_length=32)
    status = models.CharField(max_length=50, blank=True, null=True)
    provider_response = models.JSONField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"SentMessage(id={self.external_id} phone={self.phone} status={self.status})"


class WebhookEvent(models.Model):
    event_id = models.CharField(max_length=255, blank=True, null=True)
    event_type = models.CharField(max_length=100, blank=True, null=True)
    payload = models.JSONField()
    received_at = models.DateTimeField(auto_now_add=True)
    source_ip = models.GenericIPAddressField(blank=True, null=True)

    def __str__(self):
        return f"WebhookEvent(id={self.event_id} type={self.event_type} received_at={self.received_at})"
