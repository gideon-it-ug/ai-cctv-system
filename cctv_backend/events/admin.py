from datetime import timedelta

from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html

from .models import Event, Camera, Profile, DeviceToken
from .notifications import send_push


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "event_type",
        "camera_name",
        "detected_class",
        "person_count",
        "plate_number",
        "confidence_pct",
        "timestamp",
        "thumbnail",
    )
    list_filter = ("event_type", "camera_name", "timestamp")
    search_fields = ("plate_number", "camera_name", "detected_class")
    readonly_fields = ("timestamp", "image_preview")

    def confidence_pct(self, obj):
        return f"{obj.confidence * 100:.0f}%"
    confidence_pct.short_description = "Confidence"

    def thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:40px;border-radius:4px;" />', obj.image.url
            )
        return "-"
    thumbnail.short_description = "Image"

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="max-width:480px;border-radius:6px;" />', obj.image.url
            )
        return "No image"
    image_preview.short_description = "Preview"


@admin.register(Camera)
class CameraAdmin(admin.ModelAdmin):
    list_display = ("name", "last_seen", "is_online")

    def is_online(self, obj):
        return timezone.now() - obj.last_seen < timedelta(seconds=15)
    is_online.boolean = True
    is_online.short_description = "Online"


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)


@admin.register(DeviceToken)
class DeviceTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "short_token", "created_at", "updated_at")
    actions = ["send_test_notification"]

    def short_token(self, obj):
        return f"{obj.token[:24]}..."
    short_token.short_description = "Token"

    @admin.action(description="Send a test notification to the selected devices")
    def send_test_notification(self, request, queryset):
        tokens = list(queryset.values_list("token", flat=True))
        sent = send_push(
            "Test notification",
            "Push notifications are working.",
            {"event_type": "test"},
            tokens=tokens,
        )
        level = messages.SUCCESS if sent else messages.WARNING
        self.message_user(request, f"Delivered to {sent} of {len(tokens)} device(s).", level=level)