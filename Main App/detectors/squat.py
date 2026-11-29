from core.base_exercise import BaseExercise


class SquatDetector(BaseExercise):
    DOWN_THRESHOLD = 95   
    UP_THRESHOLD = 160     
    MOTION_START_THRESHOLD = 145
    MIN_VISIBILITY = 0.7
    BACK_LEAN_THRESHOLD = 125

    LEFT_HIP = 23
    LEFT_KNEE = 25
    LEFT_ANKLE = 27
    RIGHT_HIP = 24
    RIGHT_KNEE = 26
    RIGHT_ANKLE = 28
    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12

    def __init__(self):
        super().__init__()

    def process(self, landmarks):
        left_knee_angle = self.calculate_angle(
            self.get_point(landmarks, self.LEFT_HIP),
            self.get_point(landmarks, self.LEFT_KNEE),
            self.get_point(landmarks, self.LEFT_ANKLE)
        )

        right_knee_angle = self.calculate_angle(
            self.get_point(landmarks, self.RIGHT_HIP),
            self.get_point(landmarks, self.RIGHT_KNEE),
            self.get_point(landmarks, self.RIGHT_ANKLE)
        )

        left_vis = landmarks[self.LEFT_KNEE].visibility
        right_vis = landmarks[self.RIGHT_KNEE].visibility

        if left_vis >= right_vis:
            knee_angle = left_knee_angle
            hip_idx, knee_idx, ankle_idx, shoulder_idx = self.LEFT_HIP, self.LEFT_KNEE, self.LEFT_ANKLE, self.LEFT_SHOULDER
        else:
            knee_angle = right_knee_angle
            hip_idx, knee_idx, ankle_idx, shoulder_idx = self.RIGHT_HIP, self.RIGHT_KNEE, self.RIGHT_ANKLE, self.RIGHT_SHOULDER

        back_angle = self.calculate_angle(
            self.get_point(landmarks, shoulder_idx),
            self.get_point(landmarks, hip_idx),
            self.get_point(landmarks, knee_idx)
        )

        key_landmark_visible = (
            landmarks[hip_idx].visibility >= self.MIN_VISIBILITY and 
            landmarks[knee_idx].visibility >= self.MIN_VISIBILITY and 
            landmarks[ankle_idx].visibility >= self.MIN_VISIBILITY
        )

        # Rep progress percentage (0 to 100%)
        if knee_angle >= self.UP_THRESHOLD:
            self.rep_progress_pct = 0
        else:
            self.rep_progress_pct = int(min(100, max(0, (self.UP_THRESHOLD - knee_angle) / (self.UP_THRESHOLD - self.DOWN_THRESHOLD) * 100)))

        live_form_status = "Good Form"
        warning_reason = None

        if not key_landmark_visible:
            live_form_status = "Joints Occluded"
            warning_reason = "Ensure hips, knees, and ankles are visible."
        else:
            # Form check: Forward trunk lean
            if back_angle < self.BACK_LEAN_THRESHOLD:
                self.current_rep_faults.add("Excessive Forward Lean")
                live_form_status = "Excessive Forward Lean"
                warning_reason = "Keep chest upright and back straight."

            # Rep State Machine
            if knee_angle <= self.MOTION_START_THRESHOLD:
                if not self.rep_in_progress:
                    self.rep_in_progress = True
                    self.min_angle_observed = knee_angle
                    self.current_rep_faults.clear()
                else:
                    if knee_angle < self.min_angle_observed:
                        self.min_angle_observed = knee_angle

                if knee_angle <= self.DOWN_THRESHOLD:
                    self.stage = "down"

            elif knee_angle >= self.UP_THRESHOLD:
                if self.rep_in_progress:
                    # User completed ascent, evaluate rep
                    if self.min_angle_observed <= self.DOWN_THRESHOLD:
                        if "Excessive Forward Lean" in self.current_rep_faults:
                            self.record_rep_result(False, f"Rep not counted: Torso leaned too far forward ({int(back_angle)}°). Keep chest up!")
                        else:
                            self.record_rep_result(True, f"Good squat! Depth: {int(self.min_angle_observed)}°")
                    else:
                        self.record_rep_result(
                            False, 
                            f"Rep not counted: Incomplete depth (knee reached {int(self.min_angle_observed)}°, need < {self.DOWN_THRESHOLD}°). Go lower!"
                        )
                    self.stage = "up"
                else:
                    self.stage = "standing"

        # Depth status text
        if knee_angle <= self.DOWN_THRESHOLD:
            depth_status = "GOOD DEPTH"
        elif self.rep_in_progress:
            depth_status = "DESCENDING (GO LOWER)"
        else:
            depth_status = "STANDING"

        return {
            "reps": self.reps,
            "invalid_reps": self.invalid_reps,
            "form_accuracy": self.get_form_accuracy(),
            "knee_angle": int(knee_angle),
            "back_angle": int(back_angle),
            "depth_status": depth_status,
            "live_form_status": live_form_status,
            "warning_reason": warning_reason,
            "last_rep_counted": self.last_rep_counted,
            "last_rep_reason": self.last_rep_reason,
            "rep_progress_pct": self.rep_progress_pct,
            "rep_in_progress": self.rep_in_progress,
            "rep_log": list(self.rep_log)
        }
    