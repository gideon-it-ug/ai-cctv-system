from datetime import timedelta

from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html

from .models import Event, Camera, Profile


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