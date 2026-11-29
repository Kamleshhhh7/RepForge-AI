import os
import cv2
import av
import time
import numpy as np
import mediapipe as mp
import threading
from streamlit_webrtc import VideoProcessorBase
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from detectors.squat import SquatDetector
from detectors.pushup import PushUpDetector
from detectors.biceps_curl import BicepsCurlDetector
from detectors.shoulder_press import ShoulderPressDetector
from detectors.lunges import LungesDetector
from services.config.workout_config import POSE_CONNECTIONS


class VideoProcessorClass(VideoProcessorBase):
    def __init__(self):
        self._lock = threading.Lock()
        self._latest_metrics = None
        self._exercise_type = "Squats"

        model_path = os.path.join(os.getcwd(), "ml_models", "pose_landmarker_full.task")
        if not os.path.exists(model_path):
            app_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            model_path = os.path.join(app_dir, "ml_models", "pose_landmarker_full.task")
        base_option = python.BaseOptions(model_asset_path=model_path)

        options = vision.PoseLandmarkerOptions(
            base_options=base_option,
            running_mode=vision.RunningMode.VIDEO,
            min_pose_detection_confidence=0.65,
            min_pose_presence_confidence=0.65,
            min_tracking_confidence=0.65,
            output_segmentation_masks=False
        )

        self._landmarker = vision.PoseLandmarker.create_from_options(options)

        self._detectors = {
            "Squats": SquatDetector(),
            "Push-ups": PushUpDetector(),
            "Biceps Curls (Dumbbell)": BicepsCurlDetector(),
            "Shoulder Press": ShoulderPressDetector(),
            "Lunges": LungesDetector(),
        }

        self._frame_timestamps_ms = 0
    
    def set_latest_metrics(self, metrics):
        with self._lock:
            self._latest_metrics = metrics.copy()

    def get_latest_metrics(self):
        with self._lock:
            return None if self._latest_metrics is None else self._latest_metrics.copy()
        
    def set_exercise(self, exercise_type):
        with self._lock:
            if self._exercise_type != exercise_type:
                self._exercise_type = exercise_type
                detector = self._detectors.get(exercise_type)
                if detector:
                    detector.reset()

    def get_exercise(self):
        with self._lock:
            return self._exercise_type
        
    def _draw_skeleton(self, img, landmarks):
        h, w = img.shape[:2]

        for start_idx, end_idx in POSE_CONNECTIONS:
            p1 = landmarks[start_idx]
            p2 = landmarks[end_idx]

            if p1.visibility > 0.65 and p2.visibility > 0.65:
                cv2.line(
                    img,
                    (int(p1.x * w), int(p1.y * h)),
                    (int(p2.x * w), int(p2.y * h)),
                    (0, 240, 120),
                    4
                )
        
        for lm in landmarks:
            if lm.visibility > 0.65:
                cv2.circle(
                    img, 
                    (int(lm.x * w), int(lm.y * h)),
                    6,
                    (255, 100, 0),
                    -1
                )
                cv2.circle(
                    img, 
                    (int(lm.x * w), int(lm.y * h)),
                    3,
                    (255, 255, 255),
                    -1
                )
            
    def _draw_no_pose_warnings(self, img):
        h, w = img.shape[:2]
        # Dark overlay band
        overlay = img.copy()
        cv2.rectangle(overlay, (20, h//2 - 60), (w - 20, h//2 + 60), (20, 20, 40), -1)
        cv2.addWeighted(overlay, 0.75, img, 0.25, 0, img)

        cv2.putText(
            img,
            "NO POSE DETECTED",
            (w//2 - 180, h//2 - 10),
            cv2.FONT_HERSHEY_DUPLEX,
            1.0,
            (0, 165, 255),
            2,
            cv2.LINE_AA,
        )

        cv2.putText(
            img,
            "Please step into full camera frame",
            (w//2 - 200, h//2 + 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    def _draw_hud(self, img, metrics, ex_type):
        h, w = img.shape[:2]
        
        # 1. Top HUD Bar (Dark semi-transparent)
        overlay = img.copy()
        cv2.rectangle(overlay, (0, 0), (w, 65), (15, 15, 20), -1)
        cv2.addWeighted(overlay, 0.75, img, 0.25, 0, img)

        # Rep count and accuracy
        reps = metrics.get("reps", 0)
        invalid_reps = metrics.get("invalid_reps", 0)
        accuracy = metrics.get("form_accuracy", 100)
        
        cv2.putText(
            img,
            f"REPS: {reps}",
            (20, 42),
            cv2.FONT_HERSHEY_DUPLEX,
            1.0,
            (0, 255, 128),
            2,
            cv2.LINE_AA,
        )

        cv2.putText(
            img,
            f"ACCURACY: {accuracy}%",
            (180, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (220, 220, 220),
            2,
            cv2.LINE_AA,
        )

        # Live Form Status badge on top-right
        form_status = metrics.get("live_form_status", "Good Form")
        if form_status == "Good Form":
            status_color = (0, 230, 100)  # Green
            badge_text = "[ OK ] GOOD FORM"
        else:
            status_color = (0, 140, 255)  # Orange / Red
            badge_text = f"[ ! ] {form_status.upper()}"

        cv2.putText(
            img,
            badge_text,
            (w - 320, 40),
            cv2.FONT_HERSHEY_DUPLEX,
            0.68,
            status_color,
            2,
            cv2.LINE_AA,
        )

        # 2. Rep Progress Bar on left side
        pct = metrics.get("rep_progress_pct", 0)
        bar_x = 25
        bar_y_bottom = h - 60
        bar_height = 140
        bar_width = 16
        
        # Background track
        cv2.rectangle(img, (bar_x, bar_y_bottom - bar_height), (bar_x + bar_width, bar_y_bottom), (50, 50, 50), -1)
        fill_h = int((pct / 100.0) * bar_height)
        fill_color = (0, 230, 100) if pct >= 90 else (255, 180, 0)
        cv2.rectangle(img, (bar_x, bar_y_bottom - fill_h), (bar_x + bar_width, bar_y_bottom), fill_color, -1)
        cv2.rectangle(img, (bar_x, bar_y_bottom - bar_height), (bar_x + bar_width, bar_y_bottom), (200, 200, 200), 1)

        cv2.putText(
            img,
            f"{pct}%",
            (bar_x - 5, bar_y_bottom + 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (220, 220, 220),
            1,
            cv2.LINE_AA
        )

        # 3. Last Rep Banner (Notification of count or rejection reason)
        last_counted = metrics.get("last_rep_counted")
        last_reason = metrics.get("last_rep_reason", "")
        
        if last_counted is not None:
            banner_overlay = img.copy()
            cv2.rectangle(banner_overlay, (50, h - 52), (w - 20, h - 12), (20, 20, 25), -1)
            cv2.addWeighted(banner_overlay, 0.85, img, 0.15, 0, img)

            if last_counted:
                tag = "COUNTED:"
                color = (0, 240, 120)
            else:
                tag = "NOT COUNTED:"
                color = (0, 90, 255) # Red/Amber

            cv2.putText(
                img,
                f"{tag} {last_reason}",
                (60, h - 24),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                color,
                2,
                cv2.LINE_AA,
            )

        # 4. Live warning banner if active
        warning = metrics.get("warning_reason")
        if warning and form_status != "Good Form":
            cv2.putText(
                img,
                f"CORRECTION: {warning}",
                (55, 90),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 215, 255),
                2,
                cv2.LINE_AA,
            )

    def recv(self, frame):
        image = np.asarray(
            cv2.flip(frame.to_ndarray(format="bgr24"), 1),
            dtype=np.uint8
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        )

        self._frame_timestamps_ms += 33
        result = self._landmarker.detect_for_video(mp_image, self._frame_timestamps_ms)

        if result.pose_landmarks:
            landmarks = result.pose_landmarks[0]

            self._draw_skeleton(image, landmarks)

            ex_type = self.get_exercise()
            detector = self._detectors.get(ex_type)

            if detector:
                metrics = detector.process(landmarks)
                metrics["pose_detected"] = True
                self._draw_hud(image, metrics, ex_type)
                self.set_latest_metrics(metrics)
        else:
            self._draw_no_pose_warnings(image)
            with self._lock:
                if self._latest_metrics is not None:
                    self._latest_metrics["pose_detected"] = False
                else:
                    self._latest_metrics = {"pose_detected": False}

        return av.VideoFrame.from_ndarray(image, format="bgr24")
    