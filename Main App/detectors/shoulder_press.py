from core.base_exercise import BaseExercise


class ShoulderPressDetector(BaseExercise):
    UP_THRESHOLD = 155
    DOWN_THRESHOLD = 95
    MOTION_START_THRESHOLD = 110
    MIN_VISIBILITY = 0.7
    BACK_ARCH_THRESHOLD = 135

    LEFT_SHOULDER = 11
    LEFT_ELBOW = 13
    LEFT_WRIST = 15
    RIGHT_SHOULDER = 12
    RIGHT_ELBOW = 14
    RIGHT_WRIST = 16
    LEFT_HIP = 23
    RIGHT_HIP = 24
    LEFT_KNEE = 25
    RIGHT_KNEE = 26

    def __init__(self):
        super().__init__()

    def process(self, landmarks) -> dict:
        left_vis = landmarks[self.LEFT_ELBOW].visibility
        right_vis = landmarks[self.RIGHT_ELBOW].visibility

        if left_vis >= right_vis:
            shoulder_idx = self.LEFT_SHOULDER
            elbow_idx = self.LEFT_ELBOW
            wrist_idx = self.LEFT_WRIST
            hip_idx = self.LEFT_HIP
            knee_idx = self.LEFT_KNEE
        else:
            shoulder_idx = self.RIGHT_SHOULDER
            elbow_idx = self.RIGHT_ELBOW
            wrist_idx = self.RIGHT_WRIST
            hip_idx = self.RIGHT_HIP
            knee_idx = self.RIGHT_KNEE

        elbow_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx),
            self.get_point(landmarks, elbow_idx),
            self.get_point(landmarks, wrist_idx),
        )

        back_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx),
            self.get_point(landmarks, hip_idx),
            self.get_point(landmarks, knee_idx),
        )

        key_landmarks_visible = (
            landmarks[shoulder_idx].visibility > self.MIN_VISIBILITY and 
            landmarks[elbow_idx].visibility > self.MIN_VISIBILITY and 
            landmarks[wrist_idx].visibility > self.MIN_VISIBILITY
        )

        # Rep progress percentage (0 to 100%)
        if elbow_angle <= self.DOWN_THRESHOLD:
            self.rep_progress_pct = 0
        else:
            self.rep_progress_pct = int(min(100, max(0, (elbow_angle - self.DOWN_THRESHOLD) / (self.UP_THRESHOLD - self.DOWN_THRESHOLD) * 100)))

        # Extension and Back arch analysis
        if elbow_angle >= self.UP_THRESHOLD:
            extension_status = "FULL EXTENSION"
        elif elbow_angle >= 130:
            extension_status = "NEARLY EXTENDED"
        elif elbow_angle >= self.DOWN_THRESHOLD:
            extension_status = "PRESSING"
        else:
            extension_status = "START POSITION"

        if back_angle >= 160:
            back_arch_status = "Neutral"
        elif back_angle >= self.BACK_ARCH_THRESHOLD:
            back_arch_status = "Slight Arch"
        else:
            back_arch_status = "Excessive Arch"

        live_form_status = "Good Form"
        warning_reason = None

        if not key_landmarks_visible:
            live_form_status = "Joints Occluded"
            warning_reason = "Keep shoulders and arms in frame."
        else:
            if back_arch_status == "Excessive Arch":
                self.current_rep_faults.add("Excessive Lumbar Arch")
                live_form_status = "Excessive Back Arch"
                warning_reason = "Brace core — do not hyperextend lower back."

            # State machine: starts at bottom rack, presses overhead, returns down
            if elbow_angle >= self.MOTION_START_THRESHOLD:
                if not self.rep_in_progress:
                    self.rep_in_progress = True
                    self.max_angle_observed = elbow_angle
                    self.current_rep_faults.clear()
                else:
                    if elbow_angle > self.max_angle_observed:
                        self.max_angle_observed = elbow_angle

                if elbow_angle >= self.UP_THRESHOLD:
                    self.stage = "overhead"

            elif elbow_angle <= self.DOWN_THRESHOLD:
                if self.rep_in_progress:
                    if self.max_angle_observed >= self.UP_THRESHOLD:
                        if "Excessive Lumbar Arch" in self.current_rep_faults:
                            self.record_rep_result(False, "Rep not counted: Excessive lower back arch. Brace your core!")
                        else:
                            self.record_rep_result(True, f"Good shoulder press! Overhead lockout: {int(self.max_angle_observed)}°")
                    else:
                        self.record_rep_result(
                            False, 
                            f"Rep not counted: Incomplete press (arms reached {int(self.max_angle_observed)}°, need > {self.UP_THRESHOLD}°). Press fully overhead!"
                        )
                    self.stage = "racked"
                else:
                    self.stage = "ready"

        return {
            "reps": self.reps,
            "invalid_reps": self.invalid_reps,
            "form_accuracy": self.get_form_accuracy(),
            "elbow_angle": int(elbow_angle),
            "extension_status": extension_status,
            "back_arch_status": back_arch_status,
            "live_form_status": live_form_status,
            "warning_reason": warning_reason,
            "last_rep_counted": self.last_rep_counted,
            "last_rep_reason": self.last_rep_reason,
            "rep_progress_pct": self.rep_progress_pct,
            "rep_in_progress": self.rep_in_progress,
            "rep_log": list(self.rep_log)
        }
    