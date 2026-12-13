import logging
import os
import threading
from pathlib import Path

logger = logging.getLogger(__name__)

# Which event types trigger a push. Remove a type here to silence it.
PUSH_EVENT_TYPES = {"person", "vehicle", "animal", "abandoned_object", "license_plate"}

# Service-account key from Firebase console. Lives next to manage.py and is gitignored.
CREDENTIALS_PATH = Path(
    os.environ.get(
        "FIREBASE_CREDENTIALS",
        Path(__file__).resolve().parent.parent / "firebase-service-account.json",
    )
)

_firebase_ready = None  # None = not tried yet; True/False after the first attempt
_init_lock = threading.Lock()


def _init_firebase():
    global _firebase_ready
    with _init_lock:
        if _firebase_ready is not None:
            return _firebase_ready

        if not CREDENTIALS_PATH.exists():
            logger.warning("Push notifications disabled: %s not found", CREDENTIALS_PATH)
            _firebase_ready = False
            return False

        try:
            import firebase_admin
            from firebase_admin import credentials

            try:
                firebase_admin.get_app()
            except ValueError:
                firebase_admin.initialize_app(credentials.Certificate(str(CREDENTIALS_PATH)))
            _firebase_ready = True
        except Exception as exc:
            logger.exception("Push notifications disabled: Firebase init failed: %s", exc)
            _firebase_ready = False

        return _firebase_ready


def _build_text(event):
    camera = event.camera_name

    if event.event_type == "person":
        n = event.person_count
        return "Person detected", f"{n} {'person' if n == 1 else 'people'} on {camera}"
    if event.event_type == "vehicle":
        return "Vehicle detected", f"{event.detected_class or 'Vehicle'} on {camera}"
    if event.event_type == "animal":
        return "Animal detected", f"{event.detected_class or 'Animal'} on {camera}"
    if event.event_type == "abandoned_object":
        return "Abandoned object", f"Unattended item on {camera}"
    if event.event_type == "license_plate":
        return "Plate read", f"{event.plate_number or 'Unknown plate'} on {camera}"
    return "Security alert", f"Activity on {camera}"


def send_push(title, body, data=None, tokens=None):
    """
    Send a notification to the given device tokens (default: every registered device).
    Returns the number of devices it was delivered to.
    """
    from .models import DeviceToken

    if not _init_firebase():
        return 0

    from firebase_admin import messaging

    if tokens is None:
        tokens = list(DeviceToken.objects.values_list("token", flat=True))
    if not tokens:
        return 0

    message = messaging.MulticastMessage(
        notification=messaging.Notification(title=title, body=body),
        data={k: str(v) for k, v in (data or {}).items()},
        android=messaging.AndroidConfig(priority="high"),
        tokens=tokens,
    )
    response = messaging.send_each_for_multicast(message)

    # Drop tokens Firebase says are dead (app uninstalled, token rotated)
    for token, result in zip(tokens, response.responses):
        if not result.success and isinstance(result.exception, messaging.UnregisteredError):
            DeviceToken.objects.filter(token=token).delete()

    return response.success_count


def notify_event_async(event, image_url=None):
    """Fire-and-forget push for a new event, so the detector's POST isn't delayed."""
    if event.event_type not in PUSH_EVENT_TYPES:
        return

    title, body = _build_text(event)
    data = {
        "event_id": event.id,
        "event_type": event.event_type,
        "camera": event.camera_name,
        "image": image_url or "",
    }

    def _run():
        try:
            sent = send_push(title, body, data)
            print(f"[push] '{title}' sent to {sent} device(s)")
        except Exception:
            logger.exception("Push notification failed")
        finally:
            from django.db import connection
            connection.close()

    threading.Thread(target=_run, daemon=True).start()