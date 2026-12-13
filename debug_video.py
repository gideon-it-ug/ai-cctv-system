import sys
import cv2
from detector.yolo_engine import YOLOEngine

video = sys.argv[1] if len(sys.argv) > 1 else "abandoned_object.mp4"

engine = YOLOEngine(model_path="yolo11n_openvino_model/")
cap = cv2.VideoCapture(video)

fps = cap.get(cv2.CAP_PROP_FPS) or 25
step = max(1, int(fps // 2))  # sample about twice per second
frame_no = 0

print(f"Scanning {video} at about {fps:.0f} fps...")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame_no += 1
    if frame_no % step != 0:
        continue

    result = engine.infer(frame)
    seen = []
    for box in result.boxes:
        conf = float(box.conf[0])
        if conf >= 0.25:
            seen.append(f"{engine.names[int(box.cls[0])]} {conf:.2f}")

    print(f"t={frame_no / fps:5.1f}s  {', '.join(seen) if seen else '(nothing detected)'}")

cap.release()
print("Done.")