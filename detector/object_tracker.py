import os
import time
from dotenv import load_dotenv

load_dotenv()

BAG_CLASSES = {"backpack", "handbag", "suitcase"}
BAG_CONFIDENCE = float(os.getenv("BAG_CONFIDENCE", "0.30"))
STATIONARY_THRESHOLD_SECONDS = int(os.getenv("ABANDONED_SECONDS", "15"))   # bag must be still AND alone this long
ABANDONED_COOLDOWN_SECONDS = int(os.getenv("ABANDONED_COOLDOWN", "120"))   # no repeat alert for the same spot
MOVEMENT_TOLERANCE_PX = 60          # centroid can drift this much and still count as "not moved"
PERSON_PROXIMITY_PX = 150           # a person within this distance "owns" the bag
MAX_MATCH_DISTANCE_PX = 100         # max distance to match a detection to an existing tracked bag
SAME_SPOT_PX = 150                  # alerts closer than this to a recent alert are the same bag
FORGET_AFTER_SECONDS = 5            # drop tracking if the bag hasn't been seen this long
MIN_HITS = 3                        # a bag must be detected this many times before it can alert


class TrackedObject:
    def __init__(self, class_name, centroid, box, frame_id):
        now = time.time()
        self.class_name = class_name
        self.centroid = centroid
        self.box = box
        self.stationary_since = now
        self.unattended_since = now
        self.last_seen = now
        self.seen_frame = frame_id
        self.hits = 1
        self.alerted = False

    def update(self, class_name, centroid, box, frame_id):
        dx = centroid[0] - self.centroid[0]
        dy = centroid[1] - self.centroid[1]
        distance = (dx ** 2 + dy ** 2) ** 0.5

        if distance > MOVEMENT_TOLERANCE_PX:
            self.stationary_since = time.time()
            self.alerted = False

        self.class_name = class_name
        self.centroid = centroid
        self.box = box
        self.last_seen = time.time()
        self.seen_frame = frame_id
        self.hits += 1


class AbandonedObjectTracker:
    def __init__(self):
        self.tracked_objects = []
        self.recent_alerts = []  # list of (centroid, time)
        self.frame_id = 0

    def _centroid(self, box):
        x1, y1, x2, y2 = box
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def _distance(self, c1, c2):
        return ((c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2) ** 0.5

    def _recently_reported(self, centroid, now):
        self.recent_alerts = [
            (c, t) for c, t in self.recent_alerts
            if now - t < ABANDONED_COOLDOWN_SECONDS
        ]
        return any(self._distance(c, centroid) < SAME_SPOT_PX for c, _ in self.recent_alerts)

    def update(self, result, names, person_boxes):
        """
        Updates tracked bags using this frame's detections.
        Returns a list of TrackedObject instances newly flagged as abandoned this frame.
        Only bags visible in the CURRENT frame can alert, so stale tracks from a
        bag that was carried away can never fire.
        """
        self.frame_id += 1

        candidates = []
        for box in result.boxes:
            class_id = int(box.cls[0])
            class_name = names[class_id]
            confidence = float(box.conf[0])

            if class_name in BAG_CLASSES and confidence >= BAG_CONFIDENCE:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                candidates.append((confidence, class_name, (x1, y1, x2, y2)))

        # One detection per physical bag per frame: YOLO often labels the same
        # bag as backpack AND suitcase at once, so keep only the most confident box.
        candidates.sort(key=lambda c: c[0], reverse=True)
        current_detections = []
        for confidence, class_name, box in candidates:
            centroid = self._centroid(box)
            duplicate = any(
                self._distance(centroid, self._centroid(kept_box)) < MAX_MATCH_DISTANCE_PX
                for _, kept_box in current_detections
            )
            if not duplicate:
                current_detections.append((class_name, box))

        person_centroids = [self._centroid(pb) for pb in person_boxes]

        # Match detections to existing bags by position only (class labels flicker)
        for class_name, box in current_detections:
            centroid = self._centroid(box)

            best_match = None
            best_distance = MAX_MATCH_DISTANCE_PX
            for obj in self.tracked_objects:
                dist = self._distance(obj.centroid, centroid)
                if dist < best_distance:
                    best_distance = dist
                    best_match = obj

            if best_match:
                best_match.update(class_name, centroid, box, self.frame_id)
            else:
                self.tracked_objects.append(
                    TrackedObject(class_name, centroid, box, self.frame_id)
                )

        now = time.time()
        self.tracked_objects = [
            obj for obj in self.tracked_objects
            if now - obj.last_seen < FORGET_AFTER_SECONDS
        ]

        newly_abandoned = []
        for obj in self.tracked_objects:
            # Ignore bags that are not visible right now (stale/phantom tracks)
            if obj.seen_frame != self.frame_id:
                continue
            if obj.hits < MIN_HITS:
                continue

            has_nearby_person = any(
                self._distance(obj.centroid, pc) < PERSON_PROXIMITY_PX
                for pc in person_centroids
            )

            if has_nearby_person:
                # Someone is with the bag: restart the "alone" clock
                obj.unattended_since = now
                continue

            if obj.alerted:
                continue

            still_for = now - obj.stationary_since
            alone_for = now - obj.unattended_since

            if still_for >= STATIONARY_THRESHOLD_SECONDS and alone_for >= STATIONARY_THRESHOLD_SECONDS:
                obj.alerted = True
                if self._recently_reported(obj.centroid, now):
                    continue
                self.recent_alerts.append((obj.centroid, now))
                newly_abandoned.append(obj)

        return newly_abandoned