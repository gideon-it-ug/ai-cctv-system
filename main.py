import os
import cv2
import time
from dotenv import load_dotenv
from detector.yolo_engine import YOLOEngine
from detector.person_detector import PersonDetector
from detector.object_tracker import AbandonedObjectTracker, STATIONARY_THRESHOLD_SECONDS
from detector.plate_reader import PlateReader
from notifier import WhatsAppNotifier
from api_client import EventAPIClient

load_dotenv()

# --- Config (all from .env) ---
CAMERA_NAME = os.getenv("CAMERA_NAME", "Camera 1")
CAMERA_SOURCE = os.getenv("CAMERA_SOURCE", "0")
DJANGO_IP = os.getenv("DJANGO_IP", "127.0.0.1")
WHATSAPP_ENABLED = os.getenv("WHATSAPP_ENABLED", "false").lower() == "true"
WHATSAPP_PHONE = os.getenv("WHATSAPP_PHONE", "")
WHATSAPP_APIKEY = os.getenv("WHATSAPP_APIKEY", "")

FRAME_SKIP = 3
PLATE_CHECK_EVERY = 15
HEARTBEAT_INTERVAL = 5

# CAMERA_SOURCE can be: "0" (webcam), a video file path, or an RTSP URL
if CAMERA_SOURCE.isdigit():
    source = int(CAMERA_SOURCE)
    is_file = False
else:
    source = CAMERA_SOURCE
    is_file = os.path.isfile(CAMERA_SOURCE)

engine = YOLOEngine(model_path="yolo11n_openvino_model/")
detector = PersonDetector(confidence_threshold=0.5, cooldown_seconds=120)
object_tracker = AbandonedObjectTracker()
plate_reader = PlateReader()
notifier = WhatsAppNotifier(WHATSAPP_PHONE, WHATSAPP_APIKEY)
api_client = EventAPIClient(base_url=f"http://{DJANGO_IP}:8000/api/events/")


def send_whatsapp(message):
    if WHATSAPP_ENABLED:
        notifier.send_alert(message)
    else:
        print(f"[WhatsApp disabled] {message}")


def open_capture():
    cap = cv2.VideoCapture(source)
    if not is_file and isinstance(source, int):
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    return cap


cap = open_capture()

if not cap.isOpened():
    print(f"Error: Could not open camera source: {CAMERA_SOURCE}")
    exit()

print(f"System running on source: {CAMERA_SOURCE}. Press 'q' to quit.")

last_heartbeat = 0
frame_counter = 0
last_display_frame = None

while True:
    ret, frame = cap.read()

    if not ret:
        if is_file:
            # Loop the test video
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            continue
        else:
            # Live stream dropped: try to reconnect
            print("Stream lost. Reconnecting in 3 seconds...")
            cap.release()
            time.sleep(3)
            cap = open_capture()
            continue

    now = time.time()
    if now - last_heartbeat > HEARTBEAT_INTERVAL:
        api_client.send_heartbeat(CAMERA_NAME)
        last_heartbeat = now

    frame_counter += 1

    if frame_counter % FRAME_SKIP == 0:
        result = engine.infer(frame)
        names = engine.names

        detections = detector.analyze(result, names)
        abandoned_objects = object_tracker.update(result, names, detections["person_boxes"])

        annotated_frame = result.plot()
        cv2.putText(
            annotated_frame,
            f"People: {detections['person_count']}",
            (15, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.0,
            (61, 220, 132),
            2,
        )
        last_display_frame = annotated_frame

        # --- Person alert ---
        if detections["person_detected"] and detector.should_alert_person():
            print(f"ALERT: {detections['person_count']} person(s) detected!")
            image_url = api_client.send_event(
                CAMERA_NAME, "person", detections["person_confidence"], frame, detections["person_count"]
            )
            message = (
                f"SECURITY ALERT - {detections['person_count']} person(s) detected on {CAMERA_NAME} "
                f"- Confidence: {detections['person_confidence']:.0%}"
            )
            if image_url:
                message += f" - View image: {image_url}"
            send_whatsapp(message)

        # --- Vehicle alert ---
        if detections["vehicle_detected"] and detector.should_alert_vehicle():
            print(f"ALERT: Vehicle detected - {detections['vehicle_type']}")
            image_url = api_client.send_event(
                CAMERA_NAME, "vehicle", detections["vehicle_confidence"], frame,
                detected_class=detections["vehicle_type"]
            )
            message = f"VEHICLE ALERT - {detections['vehicle_type']} detected on {CAMERA_NAME}"
            if image_url:
                message += f" - View image: {image_url}"
            send_whatsapp(message)

        # --- Animal alert ---
        if detections["animal_detected"] and detector.should_alert_animal():
            print(f"ALERT: Animal detected - {detections['animal_type']}")
            image_url = api_client.send_event(
                CAMERA_NAME, "animal", detections["animal_confidence"], frame,
                detected_class=detections["animal_type"]
            )
            message = f"ANIMAL ALERT - {detections['animal_type']} detected on {CAMERA_NAME}"
            if image_url:
                message += f" - View image: {image_url}"
            send_whatsapp(message)

        # --- Abandoned object alert(s) ---
        for obj in abandoned_objects:
            print(f"ALERT: Abandoned {obj.class_name} detected!")
            image_url = api_client.send_event(CAMERA_NAME, "abandoned_object", 1.0, frame, 0)
            message = (
                f"SECURITY ALERT - Abandoned {obj.class_name} detected on {CAMERA_NAME}, "
                f"unattended for over {STATIONARY_THRESHOLD_SECONDS} seconds"
            )
            if image_url:
                message += f" - View image: {image_url}"
            send_whatsapp(message)

        # --- License plate check ---
        if frame_counter % PLATE_CHECK_EVERY == 0:
            plates = plate_reader.read_plates(frame, result, names)
            for plate_text, box in plates:
                print(f"ALERT: License plate detected - {plate_text}")
                image_url = api_client.send_event(
                    CAMERA_NAME, "license_plate", 0.8, frame, 0, plate_number=plate_text
                )
                message = f"VEHICLE DETECTED - Plate: {plate_text} on {CAMERA_NAME}"
                if image_url:
                    message += f" - View image: {image_url}"
                send_whatsapp(message)

    else:
        last_display_frame = frame

    cv2.imshow("AI CCTV", last_display_frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()