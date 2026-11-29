import math
from core.base_exercise import BaseExercise


class BicepsCurlDetector(BaseExercise):
    UP_THRESHOLD = 50
    DOWN_THRESHOLD = 150
    MOTION_START_THRESHOLD = 135
    MIN_VISIBILITY = 0.7
    ELBOW_DRIFT_TOLERANCE = 0.08
    SWING_THRESHOLD = 15

    LEFT_SHOULDER = 11
    LEFT_ELBOW = 13
    LEFT_WRIST = 15
    RIGHT_SHOULDER = 12
    RIGHT_ELBOW = 14
    RIGHT_WRIST = 16
    LEFT_HIP = 23
    RIGHT_HIP = 24

    def __init__(self):
        super().__init__()

    def process(self, landmarks) -> dict:
        left_vis = landmarks[self.LEFT_ELBOW].visibility
        right_vis = landmarks[self.RIGHT_ELBOW].visibility

        if left_vis >= right_vis:
            shoulder_idx = self.LEFT_SHOULDER
            elbow_idx = self.LEFT_ELBOW
            wrist_idx = self.LEFT_WRIST
        else:
            shoulder_idx = self.RIGHT_SHOULDER
            elbow_idx = self.RIGHT_ELBOW
            wrist_idx = self.RIGHT_WRIST

        elbow_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx),
            self.get_point(landmarks, elbow_idx),
            self.get_point(landmarks, wrist_idx),
        )

        key_landmarks_visible = (
            landmarks[shoulder_idx].visibility > self.MIN_VISIBILITY and 
            landmarks[elbow_idx].visibility > self.MIN_VISIBILITY and 
            landmarks[wrist_idx].visibility > self.MIN_VISIBILITY
        )

        # Rep progress percentage (0 to 100%)
        if elbow_angle >= self.DOWN_THRESHOLD:
            self.rep_progress_pct = 0
        else:
            self.rep_progress_pct = int(min(100, max(0, (self.DOWN_THRESHOLD - elbow_angle) / (self.DOWN_THRESHOLD - self.UP_THRESHOLD) * 100)))

        # Form checks: elbow drift & torso swing
        shoulder_x = landmarks[shoulder_idx].x
        elbow_x = landmarks[elbow_idx].x
        elbow_drift = abs(elbow_x - shoulder_x)

        if elbow_drift <= self.ELBOW_DRIFT_TOLERANCE:
            shoulder_status = "STABLE"
        else:
            shoulder_status = "ELBOW DRIFTING"

        shoulder_mid_x = (landmarks[self.LEFT_SHOULDER].x + landmarks[self.RIGHT_SHOULDER].x) / 2
        shoulder_mid_y = (landmarks[self.LEFT_SHOULDER].y + landmarks[self.RIGHT_SHOULDER].y) / 2

        hip_mid_x = (landmarks[self.LEFT_HIP].x + landmarks[self.RIGHT_HIP].x) / 2
        hip_mid_y = (landmarks[self.LEFT_HIP].y + landmarks[self.RIGHT_HIP].y) / 2

        dx = shoulder_mid_x - hip_mid_x
        dy = shoulder_mid_y - hip_mid_y
        torso_angle_from_vertical = self._safe_angle(dx, dy)

        if torso_angle_from_vertical <= self.SWING_THRESHOLD:
            swing_status = "NO SWING"
        else:
            swing_status = "SWINGING"

        live_form_status = "Good Form"
        warning_reason = None

        if not key_landmarks_visible:
            live_form_status = "Joints Occluded"
            warning_reason = "Arm/shoulder obscured from camera view."
        else:
            if swing_status == "SWINGING":
                self.current_rep_faults.add("Torso Swing")
                live_form_status = "Torso Swing"
                warning_reason = "Do not swing body — isolate your biceps."
            elif shoulder_status == "ELBOW DRIFTING":
                self.current_rep_faults.add("Elbow Drifting")
                live_form_status = "Elbow Drifting"
                warning_reason = "Keep elbows pinned to your sides."

            # State machine
            if elbow_angle <= self.MOTION_START_THRESHOLD:
                if not self.rep_in_progress:
                    self.rep_in_progress = True
                    self.min_angle_observed = elbow_angle
                    self.current_rep_faults.clear()
                else:
                    if elbow_angle < self.min_angle_observed:
                        self.min_angle_observed = elbow_angle

                if elbow_angle <= self.UP_THRESHOLD:
                    self.stage = "curled_up"

            elif elbow_angle >= self.DOWN_THRESHOLD:
                if self.rep_in_progress:
                    if self.min_angle_observed <= self.UP_THRESHOLD:
                        if "Torso Swing" in self.current_rep_faults:
                            self.record_rep_result(False, "Rep not counted: Torso swing detected. Don't use body momentum!")
                        elif "Elbow Drifting" in self.current_rep_faults:
                            self.record_rep_result(False, "Rep not counted: Elbow drifted forward. Keep elbows fixed at your ribs!")
                        else:
                            self.record_rep_result(True, f"Good bicep curl! Contraction: {int(self.min_angle_observed)}°")
                    else:
                        self.record_rep_result(
                            False, 
                            f"Rep not counted: Incomplete curl (elbow reached {int(self.min_angle_observed)}°, need < {self.UP_THRESHOLD}°). Curl higher!"
                        )
                    self.stage = "extended"
                else:
                    self.stage = "resting"

        return {
            "reps": self.reps,
            "invalid_reps": self.invalid_reps,
            "form_accuracy": self.get_form_accuracy(),
            "elbow_angle": int(elbow_angle),
            "shoulder_status": shoulder_status,
            "swing_status": swing_status,
            "live_form_status": live_form_status,
            "warning_reason": warning_reason,
            "last_rep_counted": self.last_rep_counted,
            "last_rep_reason": self.last_rep_reason,
            "rep_progress_pct": self.rep_progress_pct,
            "rep_in_progress": self.rep_in_progress,
            "rep_log": list(self.rep_log)
        }

    def _safe_angle(self, dx, dy):
        return math.degrees(math.atan2(abs(dx), abs(dy))) if dy != 0 else 0.0
    