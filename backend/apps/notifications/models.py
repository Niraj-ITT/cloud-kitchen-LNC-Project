from django.db import models


class Notification(models.Model):
    class Channel(models.TextChoices):
        CONSOLE = "CONSOLE", "Console"
        WHATSAPP = "WHATSAPP", "WhatsApp"

    event_type = models.CharField(max_length=50)
    recipient = models.CharField(max_length=120)
    message = models.TextField()
    channel = models.CharField(max_length=20, choices=Channel.choices)
    link = models.URLField(max_length=500, blank=True, default="")
    dedupe_key = models.CharField(max_length=160, null=True, blank=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.event_type} [{self.channel}] -> {self.recipient}"
